#!/usr/bin/env python3
"""Sagarmatha AI — GTK3 desktop window for Bishal OS.

Thin front-end over sagarmatha_ai.py: chat (intent tools + local
llama-server), status panel, read-only diagnose, user-controlled
memory. No fake answers: when the inference engine/model is not
installed or not running, the exact honest error from the core is
shown in the chat history.

The formatting helpers below are pure functions so they can be unit
tested without a display or GTK bindings; GTK is imported lazily in
main()/build_window() only.
"""
import json
import os
import re
import sys
import threading

sys.path.insert(0, "/usr/lib/bishal-os")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sagarmatha_ai as ai
import sagarmatha_ai_plus as plus
try:
    import sagarmatha_agent as agent
except Exception:  # agent optional, chat still works
    agent = None


# ---------------------------------------------------------- pure helpers
def status_lines(status):
    """Human-readable status panel lines from ai.status()."""
    lines = [f"Tools  {status.get('tools', 0)}"]
    hw = status.get("hardware") or {}
    if hw:
        lines.append(f"RAM  {hw.get('ram_mb', '?')} MB")
        lines.append(f"CPU  {hw.get('cpus', '?')} cores")
        lines.append(f"GPU  {'yes' if hw.get('gpu') else 'no'}")
    else:
        lines.append("Hardware  ?")
    models = status.get("models") or []
    if models:
        for m in models:
            lines.append(f"{m.get('id')}  ·  {m.get('tier')}")
    else:
        lines.append("Model  none")
    speech = status.get("speech") or {}
    lines.append("Voice  " + ("on" if speech.get("tts_espeak_ng")
                              or speech.get("stt_whisper") else "off"))
    return lines


def format_chat_result(out):
    """Render one ai.chat() result dict as chat text."""
    if "answer" in out:
        text = out["answer"]
        steps = out.get("steps") or []
        if steps:
            lines = ["", "Agent steps:"]
            for i, st in enumerate(steps, 1):
                mark = "ok" if st.get("ok") else "failed"
                lines.append(f"{i}. {st.get('tool')} [{mark}]")
            text += "\n" + "\n".join(lines)
        if out.get("sources"):
            text += "\nSources: " + ", ".join(out["sources"])
        return text
    result = out.get("result", {})
    via = out.get("via", "tool")
    return f"[{via}]\n" + json.dumps(result, indent=2, ensure_ascii=False)


def format_error(exc):
    """Honest error text — never replaced by a made-up answer."""
    return str(exc)


def format_diagnose(report):
    lines = []
    for f in report.get("findings", []):
        lines.append(f"- [{f.get('severity')}] {f.get('area')}: "
                     f"{f.get('explain')}")
        if f.get('propose') and f['propose'] != "Nothing required.":
            lines.append(f"  {f['propose']}")
    return "\n".join(lines)


def format_memory(rows):
    if not rows:
        return "Empty."
    return "\n".join(
        f"#{r['id']} [{r['role']}/{r['lang']}] {r['text'][:200]}"
        for r in rows)


def tool_lines(catalogue):
    return [t['id'] for t in catalogue]

def parse_markdown(text):
    """Split markdown into (kind, text) segments for GTK tags.
    Kinds: code (fenced), heading, bold, inline_code, plain."""
    segs, buf = [], []
    def flush():
        if buf:
            segs.append(("plain", "\n".join(buf))); buf.clear()
    in_code, code = False, []
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            if in_code:
                segs.append(("code", "\n".join(code) + "\n")); code = []
                in_code = False
            else:
                flush(); in_code = True
            continue
        if in_code:
            code.append(line); continue
        m = re.match(r"#{1,3}\s+(.*)", line)
        if m:
            flush(); segs.append(("heading", m.group(1) + "\n")); continue
        buf.append(line)
    if in_code and code:
        segs.append(("code", "\n".join(code) + "\n"))
    flush()
    out = []
    for kind, chunk in segs:
        if kind != "plain":
            out.append((kind, chunk)); continue
        for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", chunk):
            if not part:
                continue
            if part.startswith("**") and part.endswith("**"):
                out.append(("bold", part[2:-2]))
            elif part.startswith("`") and part.endswith("`"):
                out.append(("inline_code", part[1:-1]))
            else:
                out.append(("plain", part))
    return out


SHORTCUTS = {"ctrl+n": "new_chat", "ctrl+e": "export",
             "ctrl+l": "focus_input", "ctrl+shift+c": "copy",
             "ctrl+r": "regenerate"}


def context_label(messages, model=None):
    """Honest token/context indicator (estimate, labelled as such)."""
    total = sum(ai.estimate_tokens(m.get("text", "")) for m in messages)
    return f"~{total} tokens (est.)" + (f" · {model}" if model else "")



PLUS_BUTTONS = ("Files", "Index", "Web", "Artifacts", "Prompts",
                "Profile", "Models")
FEATURES = ("Agent tools", "Files (RAG)", "Web search", "Artifacts",
            "Prompts", "Profile", "Models", "Diagnose", "Memory",
            "Voice: Main / Clone / Sush", "Nepali + BS date")
SETTINGS_DEFAULTS = {"voice": "main", "model_tier": "auto",
                     "theme": "dark", "language": "en",
                     "memory": True, "tools_permission": "ask",
                     "agent": True}
SETTINGS_CHOICES = {"voice": ("main", "clone", "sush"),
                    "model_tier": ("auto", "small", "medium", "large"),
                    "theme": ("dark", "light"),
                    "language": ("en", "ne", "roman-ne"),
                    "tools_permission": ("ask", "read-only", "allow-low")}

def settings_path():
    return os.path.join(ai.data_dir(), "gui-settings.json")

def load_settings():
    cfg = dict(SETTINGS_DEFAULTS)
    try:
        with open(settings_path(), encoding="utf-8") as fh:
            cfg.update(json.load(fh))
    except Exception:
        pass
    for key, choices in SETTINGS_CHOICES.items():
        if cfg.get(key) not in choices:
            cfg[key] = SETTINGS_DEFAULTS[key]
    cfg["memory"] = bool(cfg.get("memory"))
    cfg["agent"] = bool(cfg.get("agent"))
    return cfg

def save_settings(cfg):
    clean = dict(SETTINGS_DEFAULTS); clean.update(cfg or {})
    for key, choices in SETTINGS_CHOICES.items():
        if clean.get(key) not in choices:
            raise ValueError(f"bad {key}: {clean.get(key)}")
    path = settings_path()
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(clean, fh, indent=2)
    os.chmod(path, 0o600)
    return clean


def format_rag_hits(hits, stats=None):
    if not hits:
        n = (stats or {}).get("chunks", 0)
        return (f"No local matches. Indexed chunks: {n}. "
                "Use Index to add a folder.")
    return "\n\n".join(
        f"[{h['cite']}] {h['source']}:{h['lines']}\n{h['snippet']}"
        for h in hits)


def format_web_hits(hits):
    if not hits:
        return "No web results."
    return "\n\n".join(
        f"[{h['cite']}] {h['title']}\n{h['url']}\n{h['snippet']}"
        for h in hits)


def format_artifacts(rows):
    if not rows:
        return "No artifacts yet."
    return "\n".join(f"#{r['id']} {r['name']}.{r['kind']}" for r in rows)


def web_context(hits):
    if not hits:
        return ""
    return "Web sources (cite as [n]):\n" + "\n".join(
        f"[{h['cite']}] {h['title']} {h['url']}\n{h['snippet']}"
        for h in hits) + "\n"

# ------------------------------------------------------------------ GUI
def wizard_plan(catalogue):
    """First-run wizard rows: (id, label, size_mb, licence, installed,
    recommended). Pure so it is testable without GTK."""
    return [(i["id"], i["label"], i["size_mb"], i["licence"],
             bool(i["installed"]), bool(i.get("recommended")))
            for i in catalogue]

def wizard_total_mb(plan, selected_ids):
    return sum(row[2] for row in plan if row[0] in selected_ids)


def mountain_points(width, height):
    """Subtle Himalaya mark: three peaks + sun, as fractions of box."""
    peaks = [(0.02, 0.92), (0.30, 0.28), (0.46, 0.66), (0.62, 0.12),
             (0.80, 0.58), (0.98, 0.92)]
    return ([(x * width, y * height) for x, y in peaks],
            (0.82 * width, 0.24 * height, max(3.0, 0.07 * height)))


def layout_mode(width):
    """Responsive breakpoint: narrow windows collapse the sidebar."""
    return "narrow" if width < 760 else "wide"


CSS = b"""
* { font-family: "Inter", "Cantarell", "DejaVu Sans", sans-serif; }
window { background-image: linear-gradient(150deg, #04070e 0%, #081020 46%, #0d1730 78%, #101b36 100%);
         color: #eef2fa; }
headerbar { background-image: linear-gradient(90deg, rgba(13,20,38,.94), rgba(8,13,26,.90));
            color: #f7f9fd; border-bottom: 1px solid rgba(255,255,255,.07);
            box-shadow: 0 10px 32px rgba(0,0,0,.32); padding: 6px 14px; }
headerbar .title { font-size: 14px; font-weight: 800; letter-spacing: .2px; }
headerbar .subtitle { font-size: 11px; color: rgba(210,221,240,.58); }
.glass, .sidebar, .card, .chat-card, .composer {
  background-color: #0a1224;
  background-image: linear-gradient(158deg, rgba(255,255,255,.085), rgba(255,255,255,.026) 52%, rgba(110,150,255,.05));
  border: 1px solid rgba(255,255,255,.11);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.11), 0 22px 52px rgba(0,0,0,.34);
}
.sidebar { border-radius: 0 26px 26px 0; border-left: none; padding: 26px 20px 20px; }
.card { border-radius: 16px; padding: 15px 16px; }
.card-title { color: rgba(255,255,255,.54); font-size: 10px; font-weight: 800;
              letter-spacing: 1.6px; }
.muted { color: rgba(198,211,233,.52); font-size: 11px; }
.body { color: rgba(222,232,248,.84); font-size: 12px; }
.eyebrow { color: #ff9a3d; font-size: 10px; font-weight: 800; letter-spacing: 2.2px; }
.brand { color: #ffffff; font-size: 21px; font-weight: 800; letter-spacing: -.5px; }
.accent { color: #ff9a3d; }
.chat-card { border-radius: 26px; padding: 6px; }
textview, textview text { background-color: transparent; color: #edf2fb;
                          font-size: 14px; }
.composer { border-radius: 28px; padding: 7px; }
entry { background-color: rgba(255,255,255,.04); color: #f4f7fc;
        border-radius: 22px; border: 1px solid rgba(255,255,255,.08);
        padding: 13px 18px; font-size: 14px; caret-color: #ff9a3d; }
entry:focus { border-color: rgba(255,154,61,.75);
              box-shadow: 0 0 0 3px rgba(255,138,42,.15); }
button { background-image: linear-gradient(180deg, rgba(255,255,255,.09), rgba(255,255,255,.032));
         color: rgba(235,242,252,.88); border-radius: 999px;
         border: 1px solid rgba(255,255,255,.11); padding: 8px 15px; font-size: 12px;
         box-shadow: inset 0 1px 0 rgba(255,255,255,.08); }
button:hover { background-color: rgba(255,255,255,.10);
               border-color: rgba(255,255,255,.22); }
button:active, button:checked { background-color: rgba(255,138,42,.16);
                                border-color: rgba(255,154,61,.48); }
button.ghost { background-image: none; background-color: transparent;
               border-color: transparent; box-shadow: none;
               color: rgba(205,219,240,.62); padding: 6px 10px; font-size: 11.5px; }
button.ghost:hover { background-color: rgba(255,255,255,.06); color: #ffffff; }
button.newchat { padding: 11px 16px; font-weight: 700; color: #ffffff;
                 border-color: rgba(255,154,61,.38);
                 background-image: linear-gradient(180deg, rgba(255,154,61,.20), rgba(255,138,42,.08)); }
button.send { background-image: linear-gradient(180deg, #ffa04d, #f5821f);
              color: #ffffff; font-weight: 800; border: 1px solid rgba(255,255,255,.20);
              padding: 12px 26px; box-shadow: 0 12px 30px rgba(245,130,31,.32); }
button.send:hover { background-image: linear-gradient(180deg, #ffab5e, #ff8f33); }
button.send:disabled { background-image: none; background-color: rgba(255,255,255,.08);
                       color: rgba(255,255,255,.42); box-shadow: none; }
checkbutton { color: rgba(210,221,240,.66); font-size: 11.5px; }
separator { background-color: rgba(255,255,255,.08); min-height: 1px; }
scrollbar { background-color: transparent; border: none; }
.chatrow { padding: 10px 12px; border-radius: 13px; }
row { background-color: transparent; }
row:hover { background-color: rgba(255,255,255,.05); border-radius: 13px; }
row:selected { background-color: rgba(255,138,42,.15); border-radius: 13px;
               box-shadow: inset 0 0 0 1px rgba(255,154,61,.32); }
combobox, combobox button { color: rgba(235,242,252,.9); }
scrollbar slider { background-color: rgba(255,255,255,.16); border-radius: 999px;
                   min-width: 6px; min-height: 6px; }
scrollbar slider:hover { background-color: rgba(255,255,255,.30); }
dialog { background-image: linear-gradient(158deg, #0b1428, #081020); color: #eef2fa; }
button.plus-on { border-color: rgba(255,154,61,.65); color: #ffb066; }
"""


CSS_LIGHT = b"""
window { background-image: linear-gradient(150deg, #f4f6fb, #e9eef8); color: #17233c; }
headerbar { background-image: none; background-color: #ffffff; color: #17233c; }
.sidebar, .card, .chat-card, .composer { background-color: #ffffff;
  background-image: none; border-color: rgba(20,35,70,.12); }
.brand { color: #17233c; } .body { color: #33415e; }
.muted { color: #71809c; } textview, textview text { color: #1c2942; }
entry { background-color: #f0f3fa; color: #17233c; }
button { color: #24334f; }
dialog { background-image: none; background-color: #ffffff; color: #17233c; }
"""

def _icon(Gtk, names, size=16):
    """Symbolic theme icon with graceful fallback (no emoji)."""
    for name in names:
        try:
            img = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.BUTTON)
            if img.get_storage_type() != Gtk.ImageType.EMPTY:
                img.set_pixel_size(size)
                return img
        except Exception:
            pass
    return None


def _label(Gtk, text, cls=None, wrap=True, selectable=False):
    lab = Gtk.Label(label=text, xalign=0, yalign=0)
    if cls:
        lab.get_style_context().add_class(cls)
    lab.set_line_wrap(wrap)
    lab.set_selectable(selectable)
    return lab


def _mountain_area(Gtk):
    """Small painted Himalaya accent for the sidebar brand block."""
    area = Gtk.DrawingArea()
    area.set_size_request(56, 32)
    def draw(_w, cr):
        alloc = _w.get_allocation()
        peaks, (sx, sy, sr) = mountain_points(alloc.width, alloc.height)
        cr.set_source_rgba(0.62, 0.74, 0.95, 0.92)
        cr.move_to(*peaks[0])
        for pt in peaks[1:]:
            cr.line_to(*pt)
        cr.close_path(); cr.fill()
        cr.set_source_rgba(1.0, 0.60, 0.24, 0.98)
        cr.arc(sx, sy, sr, 0, 6.2832); cr.fill()
        return False
    area.connect("draw", draw)
    return area


def build_window(Gtk, GLib):
    from gi.repository import Gdk
    win = Gtk.Window(title="Sagarmatha AI \u2014 Bishal OS")
    win.set_default_size(1280, 760)
    win.set_size_request(420, 480)
    win.connect("destroy", Gtk.main_quit)
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(
        win.get_screen(), provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    header = Gtk.HeaderBar(title="Sagarmatha AI")
    header.set_show_close_button(True)
    win.set_titlebar(header)
    root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
    win.add(root)

    state = {"chat_id": None, "busy": False, "cancel": False,
             "last_answer": "", "last_prompt": "", "attachment": None,
             "mode": "wide", "web": False, "settings": load_settings()}

    # --- sidebar: new chat, history, model, status
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    side.get_style_context().add_class("sidebar")
    side.set_size_request(296, -1)
    brand_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    brand_row.pack_start(_mountain_area(Gtk), False, False, 0)
    brand_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    brand_text.pack_start(_label(Gtk, "BISHAL OS", "eyebrow", wrap=False),
                          False, False, 0)
    brand_text.pack_start(_label(Gtk, "Sagarmatha AI", "brand", wrap=False),
                          False, False, 0)
    brand_row.pack_start(brand_text, False, False, 0)
    side.pack_start(brand_row, False, False, 0)
    new_btn = Gtk.Button(label="+  New chat")
    new_btn.get_style_context().add_class("newchat")
    side.pack_start(new_btn, False, False, 0)
    chat_list = Gtk.ListBox()
    chat_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
    list_scroll = Gtk.ScrolledWindow()
    list_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    list_scroll.add(chat_list)
    side.pack_start(_label(Gtk, "CHATS", "card-title", wrap=False),
                    False, False, 0)
    side.pack_start(list_scroll, True, True, 0)
    del_btn = Gtk.Button(label="Delete chat")
    del_btn.get_style_context().add_class("ghost")
    side.pack_start(del_btn, False, False, 0)
    side.pack_start(_label(Gtk, "MODEL", "card-title", wrap=False),
                    False, False, 0)
    model_combo = Gtk.ComboBoxText()
    side.pack_start(model_combo, False, False, 0)
    status_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    status_card.get_style_context().add_class("card")
    status_card.pack_start(_label(Gtk, "STATUS", "card-title", wrap=False),
                           False, False, 0)
    status_label = _label(Gtk, "", "body", selectable=True)
    status_card.pack_start(status_label, False, False, 0)
    side.pack_start(status_card, False, False, 0)
    settings_btn = Gtk.Button(label="Settings")
    side.pack_start(settings_btn, False, False, 0)
    root.pack_start(side, False, False, 0)

    toggle = Gtk.ToggleButton(label="Panel")
    toggle.set_active(True)
    header.pack_start(toggle)
    features_toggle = Gtk.ToggleButton(label="Features")
    header.pack_end(features_toggle)
    header_settings = Gtk.Button(label="Settings")
    header.pack_end(header_settings)
    def apply_layout(width):
        mode = layout_mode(width)
        if mode != state["mode"]:
            state["mode"] = mode
            side.set_visible(mode == "wide")
            toggle.set_active(mode == "wide")
    win.connect("size-allocate", lambda _w, a: apply_layout(a.width))
    toggle.connect("toggled", lambda b: side.set_visible(b.get_active()))

    # --- main
    main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    main_box.set_border_width(24)
    main_box.get_style_context().add_class("glass-main")
    root.pack_start(main_box, True, True, 0)
    history = Gtk.TextView(editable=False, cursor_visible=False,
                           wrap_mode=Gtk.WrapMode.WORD_CHAR)
    history.set_left_margin(24); history.set_right_margin(24)
    history.set_top_margin(20); history.set_bottom_margin(20)
    buf = history.get_buffer()
    tags = {
        "user": buf.create_tag("user", foreground="#ffab5e", weight=800,
                               scale=0.78, pixels_above_lines=14,
                               pixels_below_lines=4, justification=Gtk.Justification.RIGHT),
        "assistant": buf.create_tag("assistant", foreground="rgba(198,211,233,.55)",
                                    weight=800, scale=0.78,
                                    pixels_above_lines=14,
                                    pixels_below_lines=4),
        "error": buf.create_tag("error", foreground="#ff8a8a", weight=800,
                                scale=0.78, pixels_above_lines=14,
                                pixels_below_lines=4),
        "body": buf.create_tag("body", foreground="#e3ecf9",
                               pixels_below_lines=2),
        "user_body": buf.create_tag("user_body", foreground="#ffffff",
                                    paragraph_background="#21335c",
                                    left_margin=140, right_margin=6,
                                    pixels_above_lines=3,
                                    pixels_below_lines=3,
                                    justification=Gtk.Justification.RIGHT),
        "heading": buf.create_tag("heading", foreground="#ffffff",
                                  weight=820, scale=1.18,
                                  pixels_above_lines=8,
                                  pixels_below_lines=4),
        "bold": buf.create_tag("bold", foreground="#ffffff", weight=740),
        "code": buf.create_tag("code", foreground="#9fe8a9",
                               family="Monospace",
                               paragraph_background="#081120",
                               left_margin=10, right_margin=10,
                               pixels_above_lines=4,
                               pixels_below_lines=4),
        "inline_code": buf.create_tag("inline_code", foreground="#a9ecb2",
                                      family="Monospace",
                                      background="#0d1a30"),
    }
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.get_style_context().add_class("chat-card")
    scroll.add(history)
    main_box.pack_start(scroll, True, True, 0)
    token_label = _label(Gtk, "", "muted", wrap=False)
    token_label.set_xalign(1.0)
    main_box.pack_start(token_label, False, False, 0)

    def render_markdown(text, role="assistant"):
        for kind, chunk in parse_markdown(text):
            if role == "user" and kind == "plain":
                tag = tags["user_body"]
            else:
                tag = tags.get(kind, tags["body"])
            buf.insert_with_tags(buf.get_end_iter(), chunk, tag)
        buf.insert(buf.get_end_iter(), "\n\n")
        mark = buf.create_mark(None, buf.get_end_iter(), False)
        history.scroll_to_mark(mark, 0.0, False, 0.0, 1.0)

    def append(role, text, stream=False):
        label = "YOU" if role == "user" else "SAGARMATHA AI"
        buf.insert_with_tags(buf.get_end_iter(), label + "\n",
                             tags["error" if role == "error" else role])
        if stream and role == "assistant":
            chunks = ai.chunk_text(text)
            state["cancel"] = False
            def step(i=[0]):
                if state["cancel"] or i[0] >= len(chunks):
                    if i[0] >= len(chunks):
                        buf.insert(buf.get_end_iter(), "\n\n")
                    return False
                buf.insert_with_tags(buf.get_end_iter(), chunks[i[0]],
                                     tags["body"])
                i[0] += 1
                return True
            GLib.timeout_add(18, step)
        else:
            render_markdown(text, role)

    def current_model():
        return model_combo.get_active_text()

    def refresh_tokens():
        msgs = ai.chat_messages(state["chat_id"]) if state["chat_id"] else []
        token_label.set_text(context_label(msgs, current_model()))

    def load_chat(chat_id):
        state["chat_id"] = chat_id
        buf.set_text("")
        for m in ai.chat_messages(chat_id):
            append(m["role"], m["text"])
        refresh_tokens()

    def refresh_list(select_id=None):
        for row in chat_list.get_children():
            chat_list.remove(row)
        for c in ai.chat_list():
            row = Gtk.ListBoxRow()
            row.chat_id = c["id"]
            lab = _label(Gtk, c["title"] or "New chat", "body", wrap=False)
            lab.get_style_context().add_class("chatrow")
            row.add(lab)
            chat_list.add(row)
            if c["id"] == select_id:
                chat_list.select_row(row)
        chat_list.show_all()

    def new_chat(_w=None):
        cid = ai.chat_create(model=current_model())
        refresh_list(cid)
        load_chat(cid)
        append("assistant", "Namaste.")
    new_btn.connect("clicked", new_chat)

    def on_select(_lb, row):
        if row is not None and getattr(row, "chat_id", None) != state["chat_id"]:
            load_chat(row.chat_id)
    chat_list.connect("row-selected", on_select)

    def on_delete(_w=None):
        if state["chat_id"]:
            ai.chat_delete(state["chat_id"])
            chats = ai.chat_list()
            if chats:
                refresh_list(chats[0]["id"]); load_chat(chats[0]["id"])
            else:
                new_chat()
    del_btn.connect("clicked", on_delete)

    def refresh_status():
        try:
            st = ai.status()
            status_label.set_text("\n".join(status_lines(st)))
            models = [m["id"] for m in st.get("models", []) if m.get("pinned")]
            model_combo.remove_all()
            for mid in models:
                model_combo.append_text(mid)
            if models:
                model_combo.set_active(0)
        except Exception as exc:
            status_label.set_text(format_error(exc))
    model_combo.connect("changed", lambda _c: (
        ai.chat_set_model(state["chat_id"], current_model())
        if state["chat_id"] else None, refresh_tokens()))

    def set_busy(on):
        state["busy"] = on
        send_btn.set_sensitive(not on)
        send_btn.set_label("\u2026" if on else "Send")
        stop_btn.set_sensitive(on)

    def ask(text, prompt_for_engine=None):
        if state["busy"] or not text:
            return
        if not state["chat_id"]:
            new_chat()
        state["last_prompt"] = text
        append("user", text)
        ai.chat_add_message(state["chat_id"], "user", text)
        refresh_list(state["chat_id"])
        history_msgs = ai.chat_messages(state["chat_id"])[:-1]
        remember = remember_check.get_active()
        model = current_model()
        set_busy(True); state["cancel"] = False
        web_on = state["web"]
        agent_on = agent_check.get_active()
        def job():
            try:
                prompt = prompt_for_engine or text
                if web_on:
                    hits = plus.web_search(text, online=True)
                    prompt = web_context(hits) + prompt
                if agent_on and agent is not None:
                    out = agent.run_agent(
                        prompt, remember=remember,
                        confirm=lambda tid, args: state["settings"]["tools_permission"] == "allow-low")
                else:
                    out = ai.chat(prompt,
                                  remember=remember,
                                  history=history_msgs, model=model)
                result, error = format_chat_result(out), None
            except Exception as exc:
                result, error = None, exc
            def finish():
                set_busy(False)
                if state["cancel"]:
                    append("assistant", "Stopped.")
                    return False
                if error:
                    append("error", format_error(error))
                    ai.chat_add_message(state["chat_id"], "assistant",
                                        format_error(error))
                else:
                    state["last_answer"] = result
                    append("assistant", result, stream=True)
                    ai.chat_add_message(state["chat_id"], "assistant",
                                        result)
                refresh_tokens()
                return False
            GLib.idle_add(finish)
        threading.Thread(target=job, daemon=True).start()

    def on_send(_w=None):
        text = entry.get_text().strip()
        if not text:
            return
        entry.set_text("")
        prompt = text
        if state["attachment"]:
            name, body = state["attachment"]
            prompt = f"File {name}:\n{body}\n\n{text}"
            state["attachment"] = None
            attach_label.set_text("")
        ask(text, prompt_for_engine=prompt)

    def on_stop(_w=None):
        state["cancel"] = True
        set_busy(False)

    def on_copy(_w=None):
        if state["last_answer"]:
            clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clip.set_text(state["last_answer"], -1)

    def on_regenerate(_w=None):
        if state["last_prompt"] and not state["busy"]:
            ask(state["last_prompt"])

    def on_edit(_w=None):
        if state["last_prompt"]:
            entry.set_text(state["last_prompt"])
            entry.grab_focus()

    def on_export(_w=None):
        if not state["chat_id"]:
            return
        dlg = Gtk.FileChooserDialog(title="Export chat", transient_for=win,
                                    action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                        "Save", Gtk.ResponseType.OK)
        dlg.set_current_name("sagarmatha-chat.md")
        if dlg.run() == Gtk.ResponseType.OK:
            with open(dlg.get_filename(), "w", encoding="utf-8") as fh:
                fh.write(ai.chat_export_markdown(state["chat_id"]))
        dlg.destroy()

    def on_attach(_w=None):
        dlg = Gtk.FileChooserDialog(title="Attach text file",
                                    transient_for=win,
                                    action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                        "Open", Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK:
            path = dlg.get_filename()
            try:
                if os.path.getsize(path) > 200_000:
                    raise ValueError("file over 200 KB refused")
                with open(path, encoding="utf-8") as fh:
                    body = fh.read()
                state["attachment"] = (os.path.basename(path), body)
                attach_label.set_text(os.path.basename(path))
            except Exception as exc:
                append("error", format_error(exc))
        dlg.destroy()

    def on_diagnose(_w=None):
        if state["busy"]:
            return
        set_busy(True)
        def job():
            try:
                result, error = format_diagnose(ai.diagnose()), None
            except Exception as exc:
                result, error = None, exc
            GLib.idle_add(lambda: (set_busy(False),
                                   append("error" if error else "assistant",
                                          format_error(error) if error
                                          else result), False)[-1])
        threading.Thread(target=job, daemon=True).start()


    def on_speak(_w=None):
        text = state["last_answer"]
        if not text:
            return
        def job():
            try:
                out = ai.speak(text, voice=voice_combo.get_active_id())
                ai.play_wav(out["wav"])
            except Exception as exc:
                GLib.idle_add(lambda: (append("error", format_error(exc)), False)[-1])
        threading.Thread(target=job, daemon=True).start()

    def on_mic(_w=None):
        # Opt-in only: records 5s after this click, nothing before.
        append("assistant", "Listening 5s…")
        def job():
            try:
                wav = ai.record(5)
                text = ai.transcribe(wav)["text"]
                GLib.idle_add(lambda: (entry.set_text(text),
                                       entry.grab_focus(), False)[-1])
            except Exception as exc:
                GLib.idle_add(lambda: (append("error", format_error(exc)), False)[-1])
        threading.Thread(target=job, daemon=True).start()


    def run_bg(fn, render):
        if state["busy"]:
            return
        set_busy(True)
        def job():
            try:
                result, error = render(fn()), None
            except Exception as exc:
                result, error = None, exc
            GLib.idle_add(lambda: (set_busy(False),
                                   append("error" if error else "assistant",
                                          format_error(error) if error
                                          else result), False)[-1])
        threading.Thread(target=job, daemon=True).start()

    def on_files(_w=None):
        query = entry.get_text().strip() or state["last_prompt"]
        if not query:
            append("assistant", format_rag_hits([], plus.rag_stats()))
            return
        run_bg(lambda: plus.rag_search(query),
               lambda hits: format_rag_hits(hits, plus.rag_stats()))

    def on_index(_w=None):
        dlg = Gtk.FileChooserDialog(
            title="Index folder", transient_for=win,
            action=Gtk.FileChooserAction.SELECT_FOLDER)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                        "Index", Gtk.ResponseType.OK)
        path = dlg.get_filename() if dlg.run() == Gtk.ResponseType.OK else None
        dlg.destroy()
        if path:
            run_bg(lambda: plus.rag_index(path),
                   lambda r: f"Indexed {r['files_indexed']} files, "
                             f"{r['chunks']} chunks.")

    def on_web(btn):
        state["web"] = btn.get_active()
        ctx = btn.get_style_context()
        (ctx.add_class if state["web"] else ctx.remove_class)("plus-on")

    def _dialog(title):
        dlg = Gtk.Dialog(title=title, transient_for=win, modal=True)
        dlg.set_default_size(440, 380)
        box = dlg.get_content_area()
        box.set_spacing(10); box.set_border_width(16)
        return dlg, box

    def on_artifacts(_w=None):
        dlg, box = _dialog("Artifacts")
        lab = _label(Gtk, format_artifacts(plus.artifact_list()), "body",
                     selectable=True)
        box.pack_start(lab, True, True, 0)
        save = Gtk.Button(label="Save last answer")
        save.set_sensitive(bool(state["last_answer"]))
        def do_save(_b):
            try:
                r = plus.artifact_save("answer", state["last_answer"])
                lab.set_text(format_artifacts(plus.artifact_list())
                             + f"\nSaved {r['path']}")
            except Exception as exc:
                lab.set_text(format_error(exc))
        save.connect("clicked", do_save)
        box.pack_start(save, False, False, 0)
        dlg.add_button("Close", Gtk.ResponseType.CLOSE)
        dlg.show_all(); dlg.run(); dlg.destroy()

    def on_prompts(_w=None):
        dlg, box = _dialog("Prompts")
        names = sorted(plus.prompt_list())
        combo = Gtk.ComboBoxText()
        for n in names:
            combo.append_text(n)
        combo.set_active(0)
        box.pack_start(combo, False, False, 0)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                        "Use", Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK and combo.get_active_text():
            entry.set_text(plus.prompt_use(
                combo.get_active_text(), entry.get_text().strip()))
            entry.grab_focus()
        dlg.destroy()

    def on_profile(_w=None):
        dlg, box = _dialog("Profile")
        current = plus.profile_get()
        fields = {}
        for key in plus.PROFILE_KEYS:
            box.pack_start(_label(Gtk, key.capitalize(), "card-title",
                                  wrap=False), False, False, 0)
            e = Gtk.Entry(text=current.get(key) or "")
            fields[key] = e
            box.pack_start(e, False, False, 0)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                        "Save", Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK:
            try:
                for key, e in fields.items():
                    plus.profile_set(key, e.get_text().strip())
                append("assistant", "Profile saved.")
            except Exception as exc:
                append("error", format_error(exc))
        dlg.destroy()

    def on_wizard(_w=None):
        """First-run model download wizard. Nothing downloads until
        the user ticks models, accepts licences and presses Download;
        Skip dismisses it (tools work without models)."""
        dlg, box = _dialog("Models")
        box.pack_start(_label(
            Gtk, "Download models once, then Sagarmatha AI works "
                 "offline. Chat needs a chat model + the llama-server "
                 "engine (see status).", "body"), False, False, 0)
        plan = wizard_plan(ai.wizard_catalogue())
        checks = {}
        for mid, label, size_mb, licence, installed, rec in plan:
            text = f"{label} — {size_mb} MB · {licence}"
            if installed:
                text += " · installed"
            elif rec:
                text += " · recommended"
            chk = Gtk.CheckButton(label=text)
            chk.set_active(rec and not installed)
            chk.set_sensitive(not installed)
            checks[mid] = chk
            box.pack_start(chk, False, False, 0)
        accept = Gtk.CheckButton(
            label="I accept the licences shown above")
        box.pack_start(accept, False, False, 0)
        note = _label(Gtk, "", "muted")
        box.pack_start(note, False, False, 0)
        dlg.add_buttons("Skip", Gtk.ResponseType.CANCEL,
                        "Download", Gtk.ResponseType.OK)
        while True:
            resp = dlg.run()
            if resp != Gtk.ResponseType.OK:
                ai.wizard_mark(dismissed=True)
                break
            selected = [m for m, c in checks.items() if c.get_active()]
            if not selected:
                note.set_text("Tick at least one model, or Skip.")
                continue
            if not accept.get_active():
                note.set_text("Accept the licences to download.")
                continue
            total = wizard_total_mb(plan, selected)
            note.set_text(f"Downloading {len(selected)} model(s), "
                          f"~{total} MB…")
            dlg.set_sensitive(False)
            def job(ids=selected):
                done = []
                for mid in ids:
                    done.append(ai.wizard_download(
                        mid, accept_licence=True)["model"])
                return done
            def finish(done):
                ai.wizard_mark(dismissed=True, downloaded=done)
                append("assistant", "Downloaded: " + ", ".join(done)
                       + ". Restart the engine service if chat still "
                         "reports it unreachable.")
                refresh_status()
                dlg.destroy()
            def fail(exc):
                dlg.set_sensitive(True)
                note.set_text(format_error(exc))
            def run():
                try:
                    done = job()
                except Exception as exc:  # honest error, wizard stays
                    GLib.idle_add(fail, exc)
                else:
                    GLib.idle_add(finish, done)
            threading.Thread(target=run, daemon=True).start()
            return
        dlg.destroy()


    def apply_settings(cfg):
        state["settings"] = cfg
        try: ai.set_voice(cfg["voice"])
        except Exception: pass
        voice_combo.set_active_id(cfg["voice"])
        remember_check.set_active(cfg["memory"])
        agent_check.set_active(cfg["agent"])
        entry.set_placeholder_text(
            "Sodhnus\u2026" if cfg["language"] != "en" else "Ask\u2026")
        light = Gtk.CssProvider()
        if cfg["theme"] == "light":
            light.load_from_data(CSS_LIGHT)
            Gtk.StyleContext.add_provider_for_screen(
                win.get_screen(), light,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        state["light_provider"] = light if cfg["theme"] == "light" else None

    def on_settings(_w=None):
        cfg = dict(state["settings"])
        dlg, box = _dialog("Settings")
        dlg.set_default_size(520, 560)
        combos = {}
        rows = [("voice", "Voice", [("main", "Main (Meena)"),
                                     ("clone", "Clone (my voice)"),
                                     ("sush", "Sush (trained)")]),
                ("model_tier", "Model tier", [(t, t.title()) for t in SETTINGS_CHOICES["model_tier"]]),
                ("theme", "Theme", [("dark", "Dark"), ("light", "Light")]),
                ("language", "Language", [("en", "English"), ("ne", "Nepali"),
                                          ("roman-ne", "Roman Nepali")]),
                ("tools_permission", "Tools permission",
                 [("ask", "Ask before low-risk tools"),
                  ("read-only", "Read-only only"),
                  ("allow-low", "Allow low-risk tools")])]
        for key, title, opts in rows:
            box.pack_start(_label(Gtk, title.upper(), "card-title", wrap=False), False, False, 0)
            combo = Gtk.ComboBoxText()
            for val, lab in opts: combo.append(val, lab)
            combo.set_active_id(cfg[key]); combos[key] = combo
            box.pack_start(combo, False, False, 0)
        mem_check = Gtk.CheckButton(label="Memory (remember conversations)")
        mem_check.set_active(cfg["memory"]); box.pack_start(mem_check, False, False, 0)
        agent_set = Gtk.CheckButton(label="Agent mode (tools + planning)")
        agent_set.set_active(cfg["agent"]); box.pack_start(agent_set, False, False, 0)
        clear_mem = Gtk.Button(label="Clear memory")
        clear_mem.connect("clicked", lambda _b: ai.memory_delete(all_rows=True))
        box.pack_start(clear_mem, False, False, 0)
        box.pack_start(_label(Gtk, "Offline-first. Web search is off unless you enable it. "
                              "High-risk tools are never offered to the model.", "muted"), False, False, 0)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save", Gtk.ResponseType.OK)
        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            for key, combo in combos.items(): cfg[key] = combo.get_active_id()
            cfg["memory"] = mem_check.get_active(); cfg["agent"] = agent_set.get_active()
            apply_settings(save_settings(cfg))
            append("assistant", "Settings saved.")
        dlg.destroy()
    settings_btn.connect("clicked", on_settings)
    header_settings.connect("clicked", on_settings)

    def pill(label, handler):
        btn = Gtk.Button(label=label)
        btn.get_style_context().add_class("ghost")
        btn.connect("clicked", handler)
        return btn

    controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    for label, handler in [("Copy", on_copy), ("Regenerate", on_regenerate),
                           ("Edit", on_edit), ("Export", on_export),
                           ("Attach", on_attach),
                           ("Mic", on_mic), ("Speak", on_speak),
                           ("Diagnose", on_diagnose)]:
        controls.pack_start(pill(label, handler), False, False, 0)
    voice_combo = Gtk.ComboBoxText()
    voice_combo.append("main", "Voice: Main (Meena)")
    voice_combo.append("clone", "Voice: Clone (my voice)")
    voice_combo.append("sush", "Voice: Sush (trained)")
    voice_combo.set_active_id(ai.voice_config()["voice"])
    voice_combo.connect(
        "changed",
        lambda c: ai.set_voice(c.get_active_id()))
    controls.pack_end(voice_combo, False, False, 0)
    remember_check = Gtk.CheckButton(label="Remember")
    controls.pack_end(remember_check, False, False, 0)
    agent_check = Gtk.CheckButton(label="Agent")
    agent_check.set_active(True)  # tool loop on; uncheck = plain chat
    agent_check.set_tooltip_text(
        "Agent: plan + safe tools + reflection (low-risk actions "
        "still need confirmation in CLI)")
    controls.pack_end(agent_check, False, False, 0)
    main_box.pack_start(controls, False, False, 0)
    plus_row = Gtk.FlowBox()
    plus_row.set_selection_mode(Gtk.SelectionMode.NONE)
    plus_row.set_max_children_per_line(10)
    plus_row.set_column_spacing(8); plus_row.set_row_spacing(6)
    for label, handler in [("Files", on_files), ("Index", on_index),
                           ("Artifacts", on_artifacts),
                           ("Prompts", on_prompts),
                           ("Profile", on_profile),
                           ("Models", on_wizard)]:
        plus_row.add(pill(label, handler))
    web_btn = Gtk.ToggleButton(label="Web")
    web_btn.get_style_context().add_class("ghost")
    web_btn.set_active(False)  # off by default (privacy)
    web_btn.connect("toggled", on_web)
    plus_row.add(web_btn)
    main_box.pack_start(plus_row, False, False, 0)
    attach_label = _label(Gtk, "", "muted", wrap=False)
    main_box.pack_start(attach_label, False, False, 0)

    input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    input_row.get_style_context().add_class("composer")
    entry = Gtk.Entry(placeholder_text="Ask\u2026")
    entry.connect("activate", on_send)
    stop_btn = Gtk.Button(label="Stop")
    stop_btn.get_style_context().add_class("ghost")
    stop_btn.set_sensitive(False)
    stop_btn.connect("clicked", on_stop)
    send_btn = Gtk.Button(label="Send")
    send_btn.get_style_context().add_class("send")
    send_btn.connect("clicked", on_send)
    input_row.pack_start(entry, True, True, 0)
    input_row.pack_start(stop_btn, False, False, 0)
    input_row.pack_start(send_btn, False, False, 0)
    main_box.pack_start(input_row, False, False, 0)
    # suggestion chips (ChatGPT/Claude empty-state pattern)
    chips = Gtk.FlowBox(); chips.set_selection_mode(Gtk.SelectionMode.NONE)
    chips.set_max_children_per_line(6); chips.set_column_spacing(8)
    for text in ("Aaja kati gate ho?", "123*45 kati huncha",
                 "Disk usage hera", "Nepal ko capital k ho?",
                 "Mero home folder ma k k file cha"):
        chip = Gtk.Button(label=text); chip.get_style_context().add_class("ghost")
        chip.connect("clicked", lambda _b, t=text: ask(t))
        chips.add(chip)
    main_box.pack_start(chips, False, False, 0)
    # features panel (right rail, toggled from header)
    features_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    features_panel.get_style_context().add_class("card")
    features_panel.set_size_request(250, -1)
    features_panel.pack_start(_label(Gtk, "FEATURES", "card-title", wrap=False), False, False, 0)
    for feat in FEATURES:
        features_panel.pack_start(_label(Gtk, "•  " + feat, "body", wrap=False), False, False, 0)
    features_panel.pack_start(_label(Gtk, "TOOLS", "card-title", wrap=False), False, False, 0)
    try:
        tool_names = tool_lines(ai.tool_catalogue())
    except Exception:
        tool_names = []
    tools_label = _label(Gtk, "\n".join(tool_names[:24]), "muted")
    features_panel.pack_start(tools_label, False, False, 0)
    root.pack_start(features_panel, False, False, 0)
    def on_features(btn):
        if not btn.get_active(): return
        dlg, box = _dialog("Features")
        for feat in FEATURES:
            box.pack_start(_label(Gtk, "\u2022  " + feat, "body", wrap=False), False, False, 0)
        box.pack_start(_label(Gtk, "TOOLS", "card-title", wrap=False), False, False, 0)
        box.pack_start(_label(Gtk, "\n".join(tool_names[:24]), "muted"), False, False, 0)
        dlg.add_button("Close", Gtk.ResponseType.CLOSE)
        dlg.show_all(); dlg.run(); dlg.destroy(); btn.set_active(False)
    features_toggle.connect("toggled", on_features)

    def on_key(_w, event):
        key = Gdk.keyval_name(event.keyval).lower()
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        combo = ("ctrl+shift+" if ctrl and shift else
                 "ctrl+" if ctrl else "") + key
        action = SHORTCUTS.get(combo)
        if not action:
            return False
        {"new_chat": new_chat, "export": on_export, "copy": on_copy,
         "regenerate": on_regenerate,
         "focus_input": lambda _w=None: entry.grab_focus()}[action]()
        return True
    win.connect("key-press-event", on_key)

    refresh_status()
    apply_settings(state["settings"])
    GLib.idle_add(lambda: (features_panel.hide(), False)[-1])
    if os.environ.get("SAGARMATHA_GUI_SHOT") == "settings":
        GLib.timeout_add(600, lambda: (on_settings(), False)[-1])
    if os.environ.get("SAGARMATHA_GUI_SHOT") == "features":
        GLib.timeout_add(600, lambda: (features_toggle.set_active(True), False)[-1])
    if ai.wizard_needed():
        GLib.idle_add(on_wizard)
    if os.environ.get("SAGARMATHA_GUI_SHOT") == "settings":
        GLib.timeout_add(600, lambda: (on_settings(), False)[-1])
    if os.environ.get("SAGARMATHA_GUI_SHOT") == "features":
        GLib.timeout_add(600, lambda: (features_toggle.set_active(True), False)[-1])
    chats = ai.chat_list()
    if chats:
        refresh_list(chats[0]["id"]); load_chat(chats[0]["id"])
    else:
        new_chat()
    return win


def main():
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, GLib
    except (ImportError, ValueError) as exc:
        print("Sagarmatha AI GUI needs GTK3 bindings "
              "(python3-gi + gir1.2-gtk-3.0):", exc, file=sys.stderr)
        print("CLI still works: sagarmatha-ai status", file=sys.stderr)
        return 1
    win = build_window(Gtk, GLib)
    win.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
