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


# ------------------------------------------------------------------ GUI
def layout_mode(width):
    """Responsive breakpoint: narrow windows collapse the sidebar."""
    return "narrow" if width < 760 else "wide"


CSS = b"""
* { font-family: "Inter", "Cantarell", "DejaVu Sans", sans-serif; }
window { background-color: #0b1220; color: #e8eef8; }
headerbar { background-color: #0b1220; color: #f4f7fc;
            border-bottom: 1px solid #1e2a44; box-shadow: none;
            padding: 6px 10px; }
headerbar .title { font-size: 15px; font-weight: 700; letter-spacing: .2px; }
headerbar .subtitle { font-size: 11px; color: #8fa3c0; }
.sidebar { background-color: #0e1729; border-right: 1px solid #1c2942;
           padding: 22px 16px; }
.card { background-color: #131f36; border: 1px solid #223254;
        border-radius: 16px; padding: 16px; }
.card-title { color: #ffffff; font-size: 13px; font-weight: 700;
              letter-spacing: .6px; }
.muted { color: #93a6c4; font-size: 11px; }
.body { color: #c9d6ea; font-size: 12px; }
.brand { color: #ffffff; font-size: 19px; font-weight: 800; }
.accent { color: #ff8a2a; }
.chat-card { background-color: #0f1930; border: 1px solid #1e2c49;
             border-radius: 16px; padding: 6px; }
textview, textview text { background-color: #0f1930; color: #e6edf8;
                          font-size: 13px; }
entry { background-color: #131f36; color: #eef3fb; border-radius: 999px;
        border: 1px solid #26365a; padding: 10px 16px; caret-color: #ff8a2a; }
entry:focus { border-color: #ff8a2a; box-shadow: 0 0 0 2px rgba(255,138,42,.25); }
button { background-color: #16233d; color: #dbe6f5; border-radius: 999px;
         border: 1px solid #26365a; padding: 7px 14px; font-size: 12px; }
button:hover { background-color: #1b2c4d; border-color: #33507f; }
button.send { background-color: #f5821f; color: #ffffff; font-weight: 700;
              border: none; padding: 10px 22px; }
button.send:hover { background-color: #ff8f33; }
button.send:disabled { background-color: #6b4a2c; color: #cbb49c; }
checkbutton { color: #a9bcd8; font-size: 12px; }
separator { background-color: #1e2c49; min-height: 1px; }
scrollbar { background-color: transparent; border: none; }
.chatrow { padding: 8px 10px; border-radius: 10px; }
row:selected { background-color: #1b2c4d; border-radius: 10px; }
combobox { color: #dbe6f5; }
scrollbar slider { background-color: #2a3d63; border-radius: 999px;
                   min-width: 6px; min-height: 6px; }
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


def build_window(Gtk, GLib):
    from gi.repository import Gdk
    win = Gtk.Window(title="Sagarmatha AI \u2014 Bishal OS")
    win.set_default_size(1100, 700)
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
             "mode": "wide"}

    # --- sidebar: new chat, history, model, status
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    side.get_style_context().add_class("sidebar")
    side.set_size_request(280, -1)
    side.pack_start(_label(Gtk, "Sagarmatha AI", "brand", wrap=False),
                    False, False, 0)
    new_btn = Gtk.Button(label="+  New chat")
    side.pack_start(new_btn, False, False, 0)
    chat_list = Gtk.ListBox()
    chat_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
    list_scroll = Gtk.ScrolledWindow()
    list_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    list_scroll.add(chat_list)
    side.pack_start(list_scroll, True, True, 0)
    del_btn = Gtk.Button(label="Delete chat")
    side.pack_start(del_btn, False, False, 0)
    side.pack_start(_label(Gtk, "Model", "card-title", wrap=False),
                    False, False, 0)
    model_combo = Gtk.ComboBoxText()
    side.pack_start(model_combo, False, False, 0)
    status_label = _label(Gtk, "", "body", selectable=True)
    side.pack_start(status_label, False, False, 0)
    root.pack_start(side, False, False, 0)

    toggle = Gtk.ToggleButton(label="Panel")
    toggle.set_active(True)
    header.pack_start(toggle)
    def apply_layout(width):
        mode = layout_mode(width)
        if mode != state["mode"]:
            state["mode"] = mode
            side.set_visible(mode == "wide")
            toggle.set_active(mode == "wide")
    win.connect("size-allocate", lambda _w, a: apply_layout(a.width))
    toggle.connect("toggled", lambda b: side.set_visible(b.get_active()))

    # --- main
    main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    main_box.set_border_width(18)
    root.pack_start(main_box, True, True, 0)
    history = Gtk.TextView(editable=False, cursor_visible=False,
                           wrap_mode=Gtk.WrapMode.WORD_CHAR)
    history.set_left_margin(14); history.set_right_margin(14)
    history.set_top_margin(12); history.set_bottom_margin(12)
    buf = history.get_buffer()
    tags = {
        "user": buf.create_tag("user", foreground="#ffb26b", weight=700),
        "assistant": buf.create_tag("assistant", foreground="#ffffff",
                                    weight=700),
        "error": buf.create_tag("error", foreground="#ff7a7a", weight=700),
        "body": buf.create_tag("body", foreground="#dbe6f5"),
        "heading": buf.create_tag("heading", foreground="#ffffff",
                                  weight=800, scale=1.15),
        "bold": buf.create_tag("bold", foreground="#ffffff", weight=700),
        "code": buf.create_tag("code", foreground="#9fe8a9",
                               family="Monospace",
                               paragraph_background="#0a1424"),
        "inline_code": buf.create_tag("inline_code", foreground="#9fe8a9",
                                      family="Monospace"),
    }
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.get_style_context().add_class("chat-card")
    scroll.add(history)
    main_box.pack_start(scroll, True, True, 0)
    token_label = _label(Gtk, "", "muted", wrap=False)
    main_box.pack_start(token_label, False, False, 0)

    def render_markdown(text):
        for kind, chunk in parse_markdown(text):
            tag = tags.get(kind, tags["body"])
            buf.insert_with_tags(buf.get_end_iter(), chunk, tag)
        buf.insert(buf.get_end_iter(), "\n\n")
        mark = buf.create_mark(None, buf.get_end_iter(), False)
        history.scroll_to_mark(mark, 0.0, False, 0.0, 1.0)

    def append(role, text, stream=False):
        label = "You" if role == "user" else "Sagarmatha AI"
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
                buf.insert(buf.get_end_iter(), chunks[i[0]])
                i[0] += 1
                return True
            GLib.timeout_add(18, step)
        else:
            render_markdown(text)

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
        def job():
            try:
                out = ai.chat(prompt_for_engine or text,
                              remember=remember, history=history_msgs,
                              model=model)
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

    def pill(label, handler):
        btn = Gtk.Button(label=label)
        btn.connect("clicked", handler)
        return btn

    controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    for label, handler in [("Copy", on_copy), ("Regenerate", on_regenerate),
                           ("Edit", on_edit), ("Export", on_export),
                           ("Attach", on_attach),
                           ("Diagnose", on_diagnose)]:
        controls.pack_start(pill(label, handler), False, False, 0)
    remember_check = Gtk.CheckButton(label="Remember")
    controls.pack_end(remember_check, False, False, 0)
    main_box.pack_start(controls, False, False, 0)
    attach_label = _label(Gtk, "", "muted", wrap=False)
    main_box.pack_start(attach_label, False, False, 0)

    input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    entry = Gtk.Entry(placeholder_text="Ask\u2026  (Ctrl+N new, Ctrl+L focus)")
    entry.connect("activate", on_send)
    stop_btn = Gtk.Button(label="Stop")
    stop_btn.set_sensitive(False)
    stop_btn.connect("clicked", on_stop)
    send_btn = Gtk.Button(label="Send")
    send_btn.get_style_context().add_class("send")
    send_btn.connect("clicked", on_send)
    input_row.pack_start(entry, True, True, 0)
    input_row.pack_start(stop_btn, False, False, 0)
    input_row.pack_start(send_btn, False, False, 0)
    main_box.pack_start(input_row, False, False, 0)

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
