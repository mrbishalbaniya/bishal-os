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
try:
    import sagarmatha_duplex as duplex
except Exception:  # duplex optional, chat still works
    duplex = None


# ---------------------------------------------------------- pure helpers
# Public model branding only -- vendor/internal ids never shown.
MODEL_NAMES = {"qwen2.5-0.5b": "Sagarmatha Lite",
               "qwen2.5-1.5b": "Sagarmatha Standard",
               "qwen3-4b-instruct-2507": "Sagarmatha Pro",
               "small": "Sagarmatha Lite",
               "medium": "Sagarmatha Standard",
               "large": "Sagarmatha Pro"}
TIER_LABELS = {"auto": "Auto (by RAM)", "small": "Sagarmatha Lite",
               "medium": "Sagarmatha Standard", "large": "Sagarmatha Pro"}


def model_display(model_id):
    return MODEL_NAMES.get(model_id, "Sagarmatha AI")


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
            lines.append(m.get("name") or model_display(m.get("id")))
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

# ------------------------------------------------------- UX design tokens
# 8pt spacing grid, one type scale, WCAG-checked text colours.
SPACING = (4, 8, 12, 16, 24, 32, 48)          # every gap is one of these
TYPE_SCALE = {"meta": 11, "small": 12, "body": 15, "title": 20,
              "greeting": 28}
READING_WIDTH = 768                            # chat column max width (px)
COLOURS = {"bg": "#212121", "sidebar": "#171717", "surface": "#2f2f2f",
           "text": "#ececec", "muted": "#a8a8a8", "faint": "#9a9a9a",
           "accent": "#ff9a3d"}


def _luminance(hex_colour):
    rgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
           for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def contrast_ratio(fg, bg):
    """WCAG 2.x contrast ratio between two #rrggbb colours."""
    lo, hi = sorted((_luminance(fg), _luminance(bg)))
    return (hi + 0.05) / (lo + 0.05)


def chat_group(updated_ts, now=None):
    """Sidebar section for a chat: Today / Yesterday / Previous 7 days /
    Older, by local calendar day."""
    import datetime
    now = now or datetime.datetime.now()
    day = datetime.datetime.fromtimestamp(updated_ts).date()
    delta = (now.date() - day).days
    if delta <= 0:
        return "Today"
    if delta == 1:
        return "Yesterday"
    if delta <= 7:
        return "Previous 7 days"
    return "Older"


def markdown_markup(text):
    """Markdown -> Pango markup for message labels (escaped first)."""
    import html
    out = []
    for kind, chunk in parse_markdown(text):
        esc = html.escape(chunk)
        if kind == "bold":
            out.append(f"<b>{esc}</b>")
        elif kind == "heading":
            out.append(f'<span size="large" weight="bold">{esc}</span>')
        elif kind in ("code", "inline_code"):
            out.append(f'<span face="Monospace" foreground="#9fe8a9">'
                       f"{esc}</span>")
        else:
            out.append(esc)
    return "".join(out).strip("\n")


def context_label(messages, model=None):
    """Honest token/context indicator (estimate, labelled as such)."""
    total = sum(ai.estimate_tokens(m.get("text", "")) for m in messages)
    return f"~{total} tokens (est.)" + (f" · {model_display(model)}" if model else "")



PLUS_BUTTONS = ("Files", "Index", "Web", "Artifacts", "Prompts",
                "Profile", "Models")
FEATURES = ("Agent tools", "Files (RAG)", "Web search", "Artifacts",
            "Prompts", "Profile", "Models", "Diagnose", "Memory",
            "Voice: Main / Clone / Sush / Bishal", "Listen (Nepali ears)",
            "Duplex voice (barge-in)",
            "Watch (Sagarmatha Eyes + OCR)", "Nepali + BS date")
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


def format_vision(v):
    """Watch result -> chat text. Description first, OCR text
    second, honest gaps last; never hides a missing engine."""
    lines = []
    if v.get("description"):
        lines.append(v["description"])
    if v.get("ocr_text"):
        lines.append("Text in image (OCR "
                     + (v.get("ocr_lang") or "") + "):\n"
                     + v["ocr_text"])
    meta = (f"{v.get('format') or 'image'} "
            f"{v.get('width') or '?'}x{v.get('height') or '?'}")
    lines.append(meta + " — " + (v.get("note") or ""))
    return "\n\n".join(lines)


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
/* UX pass: 8pt grid, type scale 11/12/15/20/28, WCAG AA text,
   flat neutral surfaces, visible focus, no glass/clutter */
* { font-family: "Inter", "Cantarell", "DejaVu Sans", sans-serif; }
window { background-color: #212121; color: #ececec; }
headerbar, headerbar.titlebar, .titlebar { background-color: #212121; background-image: none; color: #ececec; border: none;
            box-shadow: none; padding: 8px 16px; min-height: 48px; }
headerbar .title { font-size: 14px; font-weight: 600; }
.sidebar { background-color: #171717; border-right: 1px solid rgba(255,255,255,.06);
           padding: 16px 12px 12px; }
.card { background-color: #2a2a2a; border: 1px solid rgba(255,255,255,.07);
        border-radius: 16px; padding: 16px; }
.card-title, .group-title { color: #9a9a9a; font-size: 11px; font-weight: 600;
              letter-spacing: .8px; }
.muted { color: #a8a8a8; font-size: 12px; }
.meta { color: #9a9a9a; font-size: 11px; }
.body { color: #dcdcdc; font-size: 13px; }
.eyebrow { color: #ff9a3d; font-size: 10px; font-weight: 700; letter-spacing: 1.8px; }
.brand { color: #ffffff; font-size: 15px; font-weight: 600; letter-spacing: -.2px; }
.accent { color: #ff9a3d; }
.greeting { color: #f2f2f2; font-size: 28px; font-weight: 600; letter-spacing: -.4px; }
.greeting-sub { color: #a8a8a8; font-size: 14px; }
.msg-assistant { color: #ececec; font-size: 15px; }
.msg-user { background-color: #2f2f2f; color: #f4f4f4; font-size: 15px;
            border-radius: 20px; padding: 10px 16px; }
.msg-error { background-color: rgba(255,90,90,.10); color: #ffb4b4;
             font-size: 14px; border-radius: 16px; padding: 12px 16px; }
.thinking { color: #a8a8a8; font-size: 14px; }
textview, textview text { background-color: transparent; color: #ececec; font-size: 15px; }
.composer { background-color: #2f2f2f; border: 1px solid rgba(255,255,255,.10);
            border-radius: 28px; padding: 4px 8px;
            box-shadow: 0 8px 24px rgba(0,0,0,.28);
            transition: border-color 160ms ease, box-shadow 160ms ease; }
.composer:focus-within { border-color: rgba(255,255,255,.32);
            box-shadow: 0 8px 24px rgba(0,0,0,.28), 0 0 0 3px rgba(255,255,255,.08); }
entry { background-color: transparent; color: #f4f4f4; border: none;
        box-shadow: none; padding: 12px 8px; font-size: 15px; caret-color: #ffffff; }
entry:focus { border: none; box-shadow: none; }
button { background-image: none; background-color: transparent; color: #ececec;
         border: none; box-shadow: none; border-radius: 10px;
         padding: 8px 12px; font-size: 13px;
         transition: background-color 140ms ease, color 140ms ease; }
button:hover { background-color: rgba(255,255,255,.07); }
button:active, button:checked { background-color: rgba(255,255,255,.12); }
button:focus { outline: 2px solid rgba(255,255,255,.45); outline-offset: -2px; }
button.ghost { color: #c9c9c9; padding: 8px; font-size: 12px; }
button.ghost:hover { background-color: rgba(255,255,255,.07); color: #ffffff; }
button.destructive:hover { background-color: rgba(255,90,90,.14); color: #ffb4b4; }
button.newchat { font-weight: 500; font-size: 14px; padding: 10px 12px; }
button.icon { border-radius: 999px; padding: 8px; min-width: 20px; min-height: 20px; }
button.chip { border: 1px solid rgba(255,255,255,.14); border-radius: 999px;
              padding: 10px 16px; color: #d8d8d8; font-size: 13px; }
button.chip:hover { background-color: rgba(255,255,255,.08); color: #ffffff;
              border-color: rgba(255,255,255,.24); }
button.send { background-color: #ffffff; color: #111111; font-weight: 700;
              border-radius: 999px; padding: 8px; min-width: 20px; min-height: 20px; }
button.send:hover { background-color: #e8e8e8; }
button.send:disabled { background-color: rgba(255,255,255,.16);
                       color: rgba(255,255,255,.35); }
checkbutton { color: #c9c9c9; font-size: 12px; }
separator { background-color: rgba(255,255,255,.08); min-height: 1px; }
scrollbar { background-color: transparent; border: none; }
scrollbar slider { background-color: rgba(255,255,255,.18); border-radius: 999px;
                   min-width: 6px; min-height: 6px; }
scrollbar slider:hover { background-color: rgba(255,255,255,.32); }
.chatrow { padding: 8px 12px; font-size: 13px; color: #dcdcdc; }
row { background-color: transparent; border-radius: 10px; }
row:hover { background-color: rgba(255,255,255,.06); }
row:selected { background-color: rgba(255,255,255,.10); }
row:selected .chatrow { color: #ffffff; }
combobox button { background-color: transparent; color: #e8e8e8;
                  font-weight: 600; font-size: 14px; border-radius: 10px; padding: 8px 12px; }
combobox button:hover { background-color: rgba(255,255,255,.07); }
menu, popover { background-color: #2a2a2a; color: #ececec;
                border: 1px solid rgba(255,255,255,.10); border-radius: 14px;
                padding: 6px; box-shadow: 0 16px 44px rgba(0,0,0,.45); }
menuitem { padding: 8px 12px; border-radius: 8px; font-size: 13px; }
menuitem:hover { background-color: rgba(255,255,255,.09); }
dialog { background-color: #242424; color: #ececec; }
button.plus-on { color: #ffb066; }
selection { background-color: rgba(255,154,61,.35); color: #ffffff; }
"""


CSS_LIGHT = b"""
window { background-color: #ffffff; color: #1a1a1a; }
headerbar, headerbar.titlebar, .titlebar { background-color: #ffffff; background-image: none; color: #1a1a1a; }
.sidebar { background-color: #f7f7f7; border-right-color: rgba(0,0,0,.07); }
.card { background-color: #f4f4f4; border-color: rgba(0,0,0,.08); }
.composer { background-color: #ffffff; border-color: rgba(0,0,0,.14); }
.composer:focus-within { border-color: rgba(0,0,0,.38);
            box-shadow: 0 8px 24px rgba(0,0,0,.10), 0 0 0 3px rgba(0,0,0,.06); }
.brand, .greeting { color: #1a1a1a; } .body, .chatrow { color: #333333; }
.muted, .greeting-sub, .thinking { color: #5f5f5f; }
.meta, .card-title, .group-title { color: #666666; }
.msg-assistant { color: #1a1a1a; }
.msg-user { background-color: #f0f0f0; color: #1a1a1a; }
textview, textview text { color: #1a1a1a; }
entry { color: #1a1a1a; caret-color: #1a1a1a; } button { color: #262626; }
button.ghost { color: #444444; }
button.chip { color: #333333; border-color: rgba(0,0,0,.16); }
button.send { background-color: #111111; color: #ffffff; }
button.send:disabled { background-color: rgba(0,0,0,.14); color: rgba(0,0,0,.35); }
row:hover { background-color: rgba(0,0,0,.05); }
row:selected { background-color: rgba(0,0,0,.08); }
row:selected .chatrow { color: #111111; }
dialog { background-color: #ffffff; color: #1a1a1a; }
"""

# Proper symbolic theme icons only -- no emoji / text glyphs as icons.
# Symbolic name first (Adwaita, shipped in both editions), then a
# non-symbolic fallback for elementary-xfce / Numix themes.
ICONS = {
    "new_chat": ("chat-message-new-symbolic", "document-new-symbolic",
                 "document-new"),
    "settings": ("preferences-system-symbolic", "emblem-system-symbolic",
                 "preferences-system"),
    "delete": ("user-trash-symbolic", "edit-delete-symbolic", "user-trash"),
    "sidebar": ("sidebar-show-symbolic", "open-menu-symbolic", "open-menu"),
    "features": ("view-grid-symbolic", "view-app-grid-symbolic",
                 "view-grid"),
    "plus": ("list-add-symbolic", "list-add"),
    "mic": ("audio-input-microphone-symbolic", "audio-input-microphone"),
    "watch": ("view-reveal-symbolic", "camera-photo-symbolic",
              "image-x-generic-symbolic", "camera-photo"),
    "more": ("view-more-horizontal-symbolic", "view-more-symbolic",
             "view-more"),
    "stop": ("media-playback-stop-symbolic", "media-playback-stop"),
    "send": ("go-up-symbolic", "document-send-symbolic", "go-up"),
    "ready": ("user-available-symbolic", "emblem-ok-symbolic",
              "emblem-default"),
    "check": ("object-select-symbolic", "emblem-ok-symbolic"),
    "attach": ("mail-attachment-symbolic", "mail-attachment"),
    "files": ("folder-symbolic", "folder"),
    "index": ("system-search-symbolic", "system-search"),
    "artifacts": ("document-save-symbolic", "document-save"),
    "prompts": ("document-edit-symbolic", "document-edit"),
    "profile": ("avatar-default-symbolic", "user-info-symbolic",
                "avatar-default"),
    "models": ("applications-science-symbolic", "cpu-symbolic",
               "applications-science"),
    "voice": ("audio-speakers-symbolic", "audio-speakers"),
    "copy": ("edit-copy-symbolic", "edit-copy"),
    "regenerate": ("view-refresh-symbolic", "view-refresh"),
    "edit": ("document-edit-symbolic", "document-edit"),
    "export": ("document-save-as-symbolic", "document-save-as"),
    "speak": ("audio-volume-high-symbolic", "audio-volume-high"),
    "diagnose": ("utilities-system-monitor-symbolic",
                 "applications-system-symbolic", "utilities-system-monitor"),
}


def _icon(Gtk, names, size=16):
    """Symbolic theme icon; skips names the active theme does not have."""
    if isinstance(names, str):
        names = ICONS.get(names, (names,))
    theme = None
    try:
        theme = Gtk.IconTheme.get_default()
    except Exception:
        pass
    for name in names:
        try:
            if theme is not None and not theme.has_icon(name):
                continue
            img = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.BUTTON)
            if img.get_storage_type() != Gtk.ImageType.EMPTY:
                img.set_pixel_size(size)
                return img
        except Exception:
            pass
    return None


def _icon_button(Gtk, btn, icon_key, label=None, size=16):
    """Put a symbolic icon (and optional text label) on a button."""
    img = _icon(Gtk, icon_key, size)
    if img is not None:
        btn.set_image(img)
        btn.set_always_show_image(True)
    if label:
        btn.set_label(label)
    return btn


def _feature_row(Gtk, text):
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    img = _icon(Gtk, "check", 14)
    if img is not None:
        row.pack_start(img, False, False, 0)
    row.pack_start(_label(Gtk, text, "body", wrap=False), False, False, 0)
    return row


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
    header = Gtk.HeaderBar()
    header.set_show_close_button(True)
    win.set_titlebar(header)
    root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
    win.add(root)

    state = {"chat_id": None, "busy": False, "cancel": False,
             "last_answer": "", "last_prompt": "", "attachment": None,
             "mode": "wide", "web": False, "settings": load_settings(),
             "duplex": None}

    # --- sidebar (Adwaita-style: flat list, footer actions)
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    side.get_style_context().add_class("sidebar")
    side.set_size_request(264, -1)
    brand_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    brand_row.pack_start(_mountain_area(Gtk), False, False, 0)
    brand_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    brand_text.pack_start(_label(Gtk, "Sagarmatha AI", "brand", wrap=False),
                          False, False, 0)
    brand_text.pack_start(_label(Gtk, "Bishal OS", "muted", wrap=False),
                          False, False, 0)
    brand_row.pack_start(brand_text, False, False, 0)
    side.pack_start(brand_row, False, False, 8)
    new_btn = _icon_button(Gtk, Gtk.Button(), "new_chat", "New chat")
    new_btn.get_style_context().add_class("newchat"); new_btn.set_alignment(0, 0.5)
    side.pack_start(new_btn, False, False, 8)
    chat_list = Gtk.ListBox()
    chat_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
    list_scroll = Gtk.ScrolledWindow()
    list_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    list_scroll.add(chat_list)
    side.pack_start(list_scroll, True, True, 0)
    side.pack_start(Gtk.Separator(), False, False, 4)
    status_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    _ready_icon = _icon(Gtk, "ready", 14)
    if _ready_icon is not None:
        status_row.pack_start(_ready_icon, False, False, 0)
    status_label = _label(Gtk, "", "muted", wrap=False)
    status_row.pack_start(status_label, False, False, 0)
    status_row.set_margin_start(8)
    side.pack_start(status_row, False, False, 0)
    footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    settings_btn = _icon_button(Gtk, Gtk.Button(), "settings", "Settings")
    settings_btn.get_style_context().add_class("ghost")
    settings_btn.set_tooltip_text("Settings")
    footer.pack_start(settings_btn, False, False, 0)
    del_btn = _icon_button(Gtk, Gtk.Button(), "delete", "Delete chat")
    del_btn.get_style_context().add_class("ghost")
    del_btn.get_style_context().add_class("destructive")
    del_btn.set_tooltip_text("Delete this chat")
    footer.pack_end(del_btn, False, False, 0)
    side.pack_start(footer, False, False, 0)
    root.pack_start(side, False, False, 0)
    model_combo = Gtk.ComboBoxText()

    toggle = _icon_button(Gtk, Gtk.ToggleButton(), "sidebar")
    toggle.get_style_context().add_class("icon")
    toggle.set_active(True)
    toggle.set_tooltip_text("Sidebar")
    header.pack_start(toggle)
    header.pack_start(model_combo)
    features_toggle = _icon_button(Gtk, Gtk.ToggleButton(), "features")
    features_toggle.get_style_context().add_class("icon")
    features_toggle.set_tooltip_text("Features")
    header.pack_end(features_toggle)
    header_settings = _icon_button(Gtk, Gtk.Button(), "settings")
    header_settings.get_style_context().add_class("icon")
    header_settings.set_tooltip_text("Settings")
    header.pack_end(header_settings)
    def apply_layout(width):
        mode = layout_mode(width)
        if mode != state["mode"]:
            state["mode"] = mode
            side.set_visible(mode == "wide")
            toggle.set_active(mode == "wide")
    win.connect("size-allocate", lambda _w, a: apply_layout(a.width))
    toggle.connect("toggled", lambda b: side.set_visible(b.get_active()))

    # --- main: one centred reading column (768px), 8pt grid
    main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    main_box.set_border_width(16)
    root.pack_start(main_box, True, True, 0)
    column_widgets = []          # widgets aligned to the reading column

    def align_column(width):
        margin = max(8, (width - READING_WIDTH) // 2)
        for w in column_widgets:
            w.set_margin_start(margin); w.set_margin_end(margin)
    win.connect("size-allocate",
                lambda _w, a: align_column(a.width - 264
                                           if side.get_visible()
                                           else a.width))

    # empty state: greeting + suggestion chips, only before first message
    empty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    empty_box.set_valign(Gtk.Align.CENTER)
    greet = _label(Gtk, "Namaste.", "greeting", wrap=False)
    greet.set_xalign(0.5); greet.set_halign(Gtk.Align.CENTER)
    empty_box.pack_start(greet, False, False, 0)
    sub = _label(Gtk, "Ask anything \u2014 offline, on this device.",
                 "greeting-sub", wrap=False)
    sub.set_xalign(0.5); sub.set_halign(Gtk.Align.CENTER)
    empty_box.pack_start(sub, False, False, 8)
    chips = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    chips.set_halign(Gtk.Align.CENTER)
    empty_box.pack_start(chips, False, False, 0)
    main_box.pack_start(empty_box, True, True, 0)

    # messages: real rows (user bubble right, assistant plain column)
    msg_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
    msg_box.set_border_width(8)
    msg_box.set_valign(Gtk.Align.START)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.add(msg_box)
    main_box.pack_start(scroll, True, True, 0)
    column_widgets.append(scroll)
    token_label = _label(Gtk, "", "meta", wrap=False)
    token_label.set_xalign(1.0)
    main_box.pack_start(token_label, False, False, 0)
    column_widgets.append(token_label)

    def _scroll_bottom():
        adj = scroll.get_vadjustment()
        GLib.idle_add(lambda: (adj.set_value(adj.get_upper()), False)[-1])

    def _message_row(role, text):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        lab = Gtk.Label(xalign=0, yalign=0)
        lab.set_line_wrap(True)
        lab.set_selectable(True)
        lab.set_markup(markdown_markup(text))
        if role == "user":
            lab.get_style_context().add_class("msg-user")
            lab.set_max_width_chars(64)
            row.pack_end(lab, False, False, 0)
        elif role == "error":
            lab.get_style_context().add_class("msg-error")
            lab.set_markup("<b>Error</b>\n" + markdown_markup(text))
            row.pack_start(lab, True, True, 0)
        else:
            lab.get_style_context().add_class("msg-assistant")
            row.pack_start(lab, True, True, 0)
        msg_box.pack_start(row, False, False, 0)
        row.show_all()
        return lab

    def _show_empty(show):
        # explicit show_all: both are no_show_all so win.show_all()
        # cannot resurrect the wrong one at startup
        if show:
            scroll.hide(); empty_box.show_all()
        else:
            empty_box.hide(); scroll.show_all()

    def append(role, text, stream=False):
        _show_empty(False)
        if stream and role == "assistant":
            lab = _message_row(role, "")
            chunks = ai.chunk_text(text)
            state["cancel"] = False
            def step(i=[0], shown=[""]):
                if state["cancel"] or i[0] >= len(chunks):
                    lab.set_markup(markdown_markup(text))
                    _scroll_bottom()
                    return False
                shown[0] += chunks[i[0]]
                lab.set_markup(markdown_markup(shown[0]))
                i[0] += 1
                _scroll_bottom()
                return True
            GLib.timeout_add(18, step)
        else:
            _message_row(role, text)
        _scroll_bottom()

    def current_model():
        return model_combo.get_active_id()

    def refresh_tokens():
        msgs = ai.chat_messages(state["chat_id"]) if state["chat_id"] else []
        token_label.set_text(context_label(msgs, current_model()))

    def load_chat(chat_id):
        state["chat_id"] = chat_id
        for child in msg_box.get_children():
            msg_box.remove(child)
        msgs = ai.chat_messages(chat_id)
        for m in msgs:
            append(m["role"], m["text"])
        _show_empty(not msgs)
        refresh_tokens()
        entry.grab_focus()

    def refresh_list(select_id=None):
        for row in chat_list.get_children():
            chat_list.remove(row)
        group = None
        for c in ai.chat_list():
            g = chat_group(c.get("updated") or 0)
            if g != group:                      # section header row
                group = g
                head = Gtk.ListBoxRow()
                head.set_selectable(False); head.set_activatable(False)
                head.chat_id = None
                hlab = _label(Gtk, g.upper(), "group-title", wrap=False)
                hlab.set_margin_start(12); hlab.set_margin_top(12)
                hlab.set_margin_bottom(4)
                head.add(hlab)
                chat_list.add(head)
            row = Gtk.ListBoxRow()
            row.chat_id = c["id"]
            title = c["title"] or "New chat"
            lab = _label(Gtk, title, "chatrow", wrap=False)
            lab.set_ellipsize(3)                # PANGO_ELLIPSIZE_END
            lab.set_single_line_mode(True)
            row.set_tooltip_text(title)
            row.add(lab)
            chat_list.add(row)
            if c["id"] == select_id:
                chat_list.select_row(row)
        chat_list.show_all()

    def new_chat(_w=None):
        cid = ai.chat_create(model=current_model())
        refresh_list(cid)
        load_chat(cid)          # empty state greets; no fake message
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
            status_label.set_text("Ready"); status_label.set_tooltip_text("\n".join(status_lines(st)))
            models = [m["id"] for m in st.get("models", []) if m.get("pinned")]
            model_combo.remove_all()
            for mid in models:
                model_combo.append(mid, model_display(mid))
            if models:
                model_combo.set_active(0)
        except Exception as exc:
            status_label.set_text(format_error(exc))
    model_combo.connect("changed", lambda _c: (
        ai.chat_set_model(state["chat_id"], current_model())
        if state["chat_id"] else None, refresh_tokens()))

    def set_busy(on):
        state["busy"] = on
        send_btn.set_visible(not on)
        stop_btn.set_visible(on)
        if not on:
            send_btn.set_sensitive(bool(entry.get_text().strip()))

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
        thinking = _message_row("assistant", "Thinking\u2026")
        thinking.get_style_context().add_class("thinking")
        thinking_row = thinking.get_parent()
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
                if thinking_row.get_parent() is msg_box:
                    msg_box.remove(thinking_row)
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
            attach_label.set_text(""); attach_label.hide()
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
                attach_label.show()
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


    def on_duplex(item):
        # Opt-in only: mic opens when toggled on, closes when off.
        # Barge-in: speaking over the reply stops playback at once.
        if not item.get_active():
            if state["duplex"] is not None:
                state["duplex"].stop()
                state["duplex"] = None
                append("assistant", "Duplex voice off. Mic closed.")
            return
        if duplex is None:
            append("error", "Duplex module unavailable.")
            item.set_active(False)
            return
        append("assistant", "Duplex voice on — bolnus, bich ma katna "
                            "ni milcha. Headphones recommended; "
                            "jawaf auna kehi second lagna sakcha.")
        def on_event(kind, payload):
            if kind == "transcript":
                GLib.idle_add(lambda: (append("user", payload),
                                       False)[-1])
            elif kind == "answer":
                GLib.idle_add(lambda: (append("assistant", payload),
                                       False)[-1])
            elif kind == "barge_in":
                GLib.idle_add(lambda: (append(
                    "assistant", "(stopped — tapai boldai)"), False)[-1])
            elif kind == "error":
                GLib.idle_add(lambda: (append(
                    "error", format_error(payload)), False)[-1])
        def job():
            session = duplex.DuplexSession(
                duplex.MicFrameSource(),
                lambda wav: ai.transcribe(wav)["text"],
                lambda text: (agent.run_agent(
                    text, confirm=lambda t, a: False)["answer"]
                    if agent is not None else
                    ai.chat(text).get("answer", "")),
                lambda text: ai.speak(
                    text, voice=voice_combo.get_active_id())["wav"],
                duplex.SubprocessPlayer(), on_event=on_event)
            state["duplex"] = session
            try:
                ai.audit({"event": "duplex_start", "via": "gui"})
                session.run()
            except Exception as exc:
                GLib.idle_add(lambda: (append(
                    "error", format_error(exc)), False)[-1])
            finally:
                ai.audit({"event": "duplex_stop", "via": "gui"})
        threading.Thread(target=job, daemon=True).start()

    def on_watch(_w=None):
        # Opt-in only: reads the one image the user picks here.
        dlg = Gtk.FileChooserDialog(title="Watch image",
                                    transient_for=win,
                                    action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                        "Watch", Gtk.ResponseType.OK)
        filt = Gtk.FileFilter()
        filt.set_name("Images")
        for pat in ("*.png", "*.jpg", "*.jpeg", "*.gif", "*.webp"):
            filt.add_pattern(pat)
        dlg.add_filter(filt)
        path = dlg.get_filename() if dlg.run() == Gtk.ResponseType.OK \
            else None
        dlg.destroy()
        if not path:
            return
        question = entry.get_text().strip() or None
        append("user", "Watch: " + os.path.basename(path)
               + ((" — " + question) if question else ""))
        run_bg(lambda: plus.vision(path, question), format_vision)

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
        pass  # menu check state is the indicator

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
                append("assistant", "Downloaded: " + ", ".join(model_display(d) for d in done)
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
            "Sodhnus\u2026" if cfg["language"] != "en"
            else "Ask anything")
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
                                     ("sush", "Sush (trained)"),
                                     ("bishal", "Bishal (my voice)")]),
                ("model_tier", "Model", [(t, TIER_LABELS[t]) for t in SETTINGS_CHOICES["model_tier"]]),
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

    # --- composer only: every secondary action lives in popover menus
    voice_combo = Gtk.ComboBoxText()
    voice_combo.append("main", "Voice: Main (Meena)")
    voice_combo.append("clone", "Voice: Clone (my voice)")
    voice_combo.append("sush", "Voice: Sush (trained)")
    voice_combo.append("bishal", "Voice: Bishal (my voice)")
    voice_combo.set_active_id(ai.voice_config()["voice"])
    voice_combo.connect("changed", lambda c: ai.set_voice(c.get_active_id()))

    def _menu_item(menu, label, handler, icon_key=None):
        item = Gtk.MenuItem()
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        img = _icon(Gtk, icon_key, 16) if icon_key else None
        if img is not None:
            row.pack_start(img, False, False, 0)
        row.pack_start(Gtk.Label(label=label, xalign=0), False, False, 0)
        item.add(row)
        item.connect("activate", lambda _i: handler())
        menu.append(item)
        return item

    def _check_item(menu, label, active=False):
        item = Gtk.CheckMenuItem(label=label)
        item.set_active(active)
        menu.append(item)
        return item

    plus_menu = Gtk.Menu()
    agent_check = _check_item(plus_menu, "Agent mode", True)
    remember_check = _check_item(plus_menu, "Remember")
    web_btn = _check_item(plus_menu, "Web search")
    web_btn.connect("toggled", on_web)  # off by default (privacy)
    duplex_check = _check_item(plus_menu, "Duplex voice")
    duplex_check.connect("toggled", on_duplex)  # off by default
    plus_menu.append(Gtk.SeparatorMenuItem())
    for label, handler, icon_key in [
            ("Watch image", on_watch, "watch"),
            ("Attach file", on_attach, "attach"), ("Files", on_files, "files"),
            ("Index files", on_index, "index"),
            ("Artifacts", on_artifacts, "artifacts"),
            ("Prompts", on_prompts, "prompts"),
            ("Profile", on_profile, "profile"),
            ("Models", on_wizard, "models")]:
        _menu_item(plus_menu, label, handler, icon_key)
    voice_menu = Gtk.Menu()
    for vid, vlabel in [("main", "Main (Meena)"), ("clone", "Clone"),
                        ("sush", "Sush (trained)"),
                        ("bishal", "Bishal (my voice)")]:
        _menu_item(voice_menu, vlabel,
                   lambda v=vid: voice_combo.set_active_id(v))
    voice_item = Gtk.MenuItem()
    _vrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    _vimg = _icon(Gtk, "voice", 16)
    if _vimg is not None:
        _vrow.pack_start(_vimg, False, False, 0)
    _vrow.pack_start(Gtk.Label(label="Voice", xalign=0), False, False, 0)
    voice_item.add(_vrow)
    voice_item.set_submenu(voice_menu)
    plus_menu.append(voice_item)
    plus_menu.show_all()

    more_menu = Gtk.Menu()
    for label, handler, icon_key in [
            ("Copy answer", on_copy, "copy"),
            ("Regenerate", on_regenerate, "regenerate"),
            ("Edit prompt", on_edit, "edit"),
            ("Export chat", on_export, "export"),
            ("Speak answer", on_speak, "speak"),
            ("Diagnose", on_diagnose, "diagnose")]:
        _menu_item(more_menu, label, handler, icon_key)
    more_menu.show_all()

    attach_label = _label(Gtk, "", "muted", wrap=False)
    attach_label.set_no_show_all(True)   # no empty row stealing space
    main_box.pack_start(attach_label, False, False, 0)
    column_widgets.append(attach_label)
    input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    input_row.get_style_context().add_class("composer")
    column_widgets.append(input_row)     # aligned with reading column
    plus_btn = _icon_button(Gtk, Gtk.MenuButton(), "plus", size=18)
    plus_btn.get_style_context().add_class("icon")
    plus_btn.set_popup(plus_menu)
    plus_btn.set_tooltip_text("Tools and attachments")
    entry = Gtk.Entry(placeholder_text="Ask anything")
    entry.connect("activate", on_send)
    entry.get_accessible().set_name("Message Sagarmatha AI")
    mic_btn = _icon_button(Gtk, Gtk.Button(), "mic", size=18)
    mic_btn.get_style_context().add_class("icon")
    mic_btn.set_tooltip_text("Voice input")
    mic_btn.connect("clicked", on_mic)
    watch_btn = _icon_button(Gtk, Gtk.Button(), "watch", size=18)
    watch_btn.get_style_context().add_class("icon")
    watch_btn.set_tooltip_text("Watch image")
    watch_btn.connect("clicked", on_watch)
    more_btn = _icon_button(Gtk, Gtk.MenuButton(), "more", size=18)
    more_btn.get_style_context().add_class("icon")
    more_btn.set_popup(more_menu)
    more_btn.set_tooltip_text("More actions")
    stop_btn = _icon_button(Gtk, Gtk.Button(), "stop", size=16)
    stop_btn.get_style_context().add_class("send")
    stop_btn.set_no_show_all(True)
    stop_btn.connect("clicked", on_stop)
    send_btn = _icon_button(Gtk, Gtk.Button(), "send", size=18)
    send_btn.get_style_context().add_class("send")
    send_btn.set_tooltip_text("Send")
    send_btn.get_accessible().set_name("Send message")
    send_btn.set_sensitive(False)        # enabled only with text
    send_btn.connect("clicked", on_send)
    entry.connect("changed", lambda e: send_btn.set_sensitive(
        bool(e.get_text().strip()) and not state["busy"]))
    for btn, name in ((plus_btn, "Tools and attachments"),
                      (mic_btn, "Voice input"),
                      (watch_btn, "Watch image"),
                      (more_btn, "More actions"),
                      (stop_btn, "Stop generating")):
        btn.get_accessible().set_name(name)
    input_row.pack_start(plus_btn, False, False, 0)
    input_row.pack_start(entry, True, True, 0)
    input_row.pack_start(more_btn, False, False, 0)
    input_row.pack_start(watch_btn, False, False, 0)
    input_row.pack_start(mic_btn, False, False, 0)
    input_row.pack_start(stop_btn, False, False, 0)
    input_row.pack_start(send_btn, False, False, 0)
    main_box.pack_start(input_row, False, False, 0)
    # suggestion chips live in the empty state only (no permanent clutter)
    for text in ("Aaja kati gate ho?", "123*45 kati huncha",
                 "Disk usage hera", "Nepal ko capital k ho?"):
        chip = Gtk.Button(label=text); chip.get_style_context().add_class("chip")
        chip.connect("clicked", lambda _b, t=text: ask(t))
        chips.pack_start(chip, False, False, 0)
    # features panel (right rail, toggled from header)
    features_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    features_panel.get_style_context().add_class("sidebar")
    features_panel.set_size_request(250, -1)
    features_panel.pack_start(_label(Gtk, "FEATURES", "card-title", wrap=False), False, False, 0)
    for feat in FEATURES:
        features_panel.pack_start(_feature_row(Gtk, feat), False, False, 0)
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
            box.pack_start(_feature_row(Gtk, feat), False, False, 0)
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
    # win.show_all() in main() runs after this; re-assert which of
    # empty-state / messages is visible once the window is mapped
    GLib.idle_add(lambda: (_show_empty(
        not (state["chat_id"] and ai.chat_messages(state["chat_id"]))),
        False)[-1])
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
