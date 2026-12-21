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
import sys
import threading

sys.path.insert(0, "/usr/lib/bishal-os")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sagarmatha_ai as ai


# ---------------------------------------------------------- pure helpers
def status_lines(status):
    """Human-readable status panel lines from ai.status()."""
    lines = [f"Assistant: {status.get('assistant', 'Sagarmatha AI')}",
             f"Safe tools: {status.get('tools', 0)}"]
    hw = status.get("hardware") or {}
    if hw:
        lines.append(f"RAM: {hw.get('ram_mb', '?')} MB")
        lines.append(f"CPU cores: {hw.get('cpus', '?')}")
        lines.append(f"GPU: {'yes' if hw.get('gpu') else 'no'}")
    else:
        lines.append("Hardware: unknown (engine module missing)")
    models = status.get("models") or []
    if models:
        lines.append("Models:")
        for m in models:
            pinned = "pinned" if m.get("pinned") else "not pinned yet"
            lines.append(f"  {m.get('id')} ({m.get('tier')}, {pinned})")
    else:
        lines.append("Models: none registered")
    speech = status.get("speech") or {}
    lines.append("Voice: " + ("available" if speech.get("tts_espeak_ng")
                              or speech.get("stt_whisper")
                              else "not installed (no microphone use)"))
    lines.append(f"Inference: {status.get('inference', '')}")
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
    return ("Sagarmatha AI could not answer: " + str(exc) +
            "\n(No fake answer was generated. Install/start the local "
            "engine and model, or ask a system question like "
            "'disk usage'.)")


def format_diagnose(report):
    lines = ["Diagnosis (read-only, no changes made):"]
    for f in report.get("findings", []):
        lines.append(f"- [{f.get('severity')}] {f.get('area')}: "
                     f"{f.get('explain')}")
        lines.append(f"  Next: {f.get('propose')}")
    return "\n".join(lines)


def format_memory(rows):
    if not rows:
        return "Memory is empty. Nothing is stored unless you tick " \
               "'Remember' when chatting."
    return "\n".join(
        f"#{r['id']} [{r['role']}/{r['lang']}] {r['text'][:200]}"
        for r in rows)


def tool_lines(catalogue):
    return [f"{t['id']} [{t['risk']}] — {t['desc']}"
            for t in catalogue]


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
           padding: 18px 14px; }
.card { background-color: #131f36; border: 1px solid #223254;
        border-radius: 14px; padding: 14px; }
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
    win = Gtk.Window(title="Sagarmatha AI \u2014 Bishal OS")
    win.set_default_size(1040, 680)
    win.set_size_request(420, 480)
    win.connect("destroy", Gtk.main_quit)

    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(
        win.get_screen(), provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    header = Gtk.HeaderBar(title="Sagarmatha AI",
                           subtitle="Local \u00b7 private \u00b7 Bishal OS")
    header.set_show_close_button(True)
    win.set_titlebar(header)

    root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
    win.add(root)

    # --- sidebar: brand + status card + tools card
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    side.get_style_context().add_class("sidebar")
    side.set_size_request(292, -1)

    brand_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    mark = _icon(Gtk, ["weather-clear-symbolic", "emblem-favorite-symbolic"], 26)
    if mark:
        brand_row.pack_start(mark, False, False, 0)
    brand_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    brand_col.pack_start(_label(Gtk, "Sagarmatha AI", "brand", wrap=False),
                         False, False, 0)
    brand_col.pack_start(_label(Gtk, "Nothing leaves this machine.",
                                "muted"), False, False, 0)
    brand_row.pack_start(brand_col, True, True, 0)
    side.pack_start(brand_row, False, False, 0)

    status_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    status_card.get_style_context().add_class("card")
    status_card.pack_start(_label(Gtk, "STATUS", "card-title", wrap=False),
                           False, False, 0)
    status_label = _label(Gtk, "", "body", selectable=True)
    status_card.pack_start(status_label, False, False, 0)
    side.pack_start(status_card, False, False, 0)

    tools_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    tools_card.get_style_context().add_class("card")
    tools_card.pack_start(_label(Gtk, "SAFE TOOLS", "card-title", wrap=False),
                          False, False, 0)
    tools_label = _label(Gtk, "", "body")
    tools_scroll = Gtk.ScrolledWindow()
    tools_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    tools_scroll.add(tools_label)
    tools_card.pack_start(tools_scroll, True, True, 0)
    side.pack_start(tools_card, True, True, 0)
    root.pack_start(side, False, False, 0)

    # sidebar toggle (header) + responsive collapse
    toggle = Gtk.ToggleButton()
    ticon = _icon(Gtk, ["sidebar-show-symbolic", "view-sidebar-symbolic",
                        "open-menu-symbolic"])
    if ticon:
        toggle.add(ticon)
    else:
        toggle.set_label("Panel")
    toggle.set_active(True)
    toggle.set_tooltip_text("Show / hide panel")
    header.pack_start(toggle)
    state = {"mode": "wide", "user": True}

    def apply_layout(width):
        mode = layout_mode(width)
        if mode != state["mode"]:
            state["mode"] = mode
            show = mode == "wide"
            side.set_visible(show)
            toggle.set_active(show)
    win.connect("size-allocate",
                lambda _w, alloc: apply_layout(alloc.width))
    toggle.connect("toggled",
                   lambda btn: side.set_visible(btn.get_active()))

    # --- main column
    main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    main_box.set_border_width(16)
    root.pack_start(main_box, True, True, 0)

    history = Gtk.TextView(editable=False, cursor_visible=False,
                           wrap_mode=Gtk.WrapMode.WORD_CHAR)
    history.set_left_margin(14)
    history.set_right_margin(14)
    history.set_top_margin(12)
    history.set_bottom_margin(12)
    history.set_pixels_below_lines(4)
    buf = history.get_buffer()
    tags = {
        "user": buf.create_tag("user", foreground="#ffb26b", weight=700),
        "assistant": buf.create_tag("assistant", foreground="#ffffff",
                                    weight=700),
        "error": buf.create_tag("error", foreground="#ff7a7a", weight=700),
        "system": buf.create_tag("system", foreground="#8fa3c0", style=2),
        "body": buf.create_tag("body", foreground="#dbe6f5"),
    }
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.get_style_context().add_class("chat-card")
    scroll.add(history)
    main_box.pack_start(scroll, True, True, 0)

    def append(role, text):
        label = {"user": "You", "assistant": "Sagarmatha AI",
                 "error": "Sagarmatha AI", "system": "Note"}[role]
        buf.insert_with_tags(buf.get_end_iter(), label + "\n", tags[role])
        buf.insert_with_tags(buf.get_end_iter(),
                             text.rstrip() + "\n\n", tags["body"])
        mark = buf.create_mark(None, buf.get_end_iter(), False)
        history.scroll_to_mark(mark, 0.0, False, 0.0, 1.0)

    def refresh_status():
        try:
            status_label.set_text("\n".join(status_lines(ai.status())))
            tools_label.set_text("\n".join(
                tool_lines(ai.tool_catalogue())))
        except Exception as exc:
            status_label.set_text(format_error(exc))

    busy = {"on": False}

    def run_async(work, on_done):
        if busy["on"]:
            return
        busy["on"] = True
        send_btn.set_sensitive(False)
        send_btn.set_label("Working\u2026")

        def job():
            try:
                result, error = work(), None
            except Exception as exc:
                result, error = None, exc

            def finish():
                busy["on"] = False
                send_btn.set_sensitive(True)
                send_btn.set_label("Send")
                on_done(result, error)
                return False
            GLib.idle_add(finish)
        threading.Thread(target=job, daemon=True).start()

    def on_send(_widget=None):
        text = entry.get_text().strip()
        if not text or busy["on"]:
            return
        entry.set_text("")
        append("user", text)
        remember = remember_check.get_active()
        run_async(lambda: ai.chat(text, remember=remember),
                  lambda out, err: append(
                      "error" if err else "assistant",
                      format_error(err) if err
                      else format_chat_result(out)))

    def on_diagnose(_widget=None):
        append("system", "Running read-only diagnosis\u2026")
        run_async(ai.diagnose,
                  lambda rep, err: append(
                      "error" if err else "assistant",
                      format_error(err) if err
                      else format_diagnose(rep)))

    def on_memory(_widget=None):
        dialog = Gtk.Dialog(title="Memory", transient_for=win, modal=True)
        dialog.add_buttons("Delete all", 2, "Close", Gtk.ResponseType.CLOSE)
        view = Gtk.TextView(editable=False,
                            wrap_mode=Gtk.WrapMode.WORD_CHAR)
        try:
            view.get_buffer().set_text(format_memory(ai.memory_list(50)))
        except Exception as exc:
            view.get_buffer().set_text(format_error(exc))
        mscroll = Gtk.ScrolledWindow()
        mscroll.set_size_request(560, 320)
        mscroll.add(view)
        dialog.get_content_area().pack_start(mscroll, True, True, 0)
        dialog.show_all()
        if dialog.run() == 2:
            confirm = Gtk.MessageDialog(
                transient_for=dialog, modal=True,
                message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.OK_CANCEL,
                text="Delete ALL stored memory?")
            if confirm.run() == Gtk.ResponseType.OK:
                deleted = ai.memory_delete(all_rows=True)
                append("system", f"Deleted {deleted} memory rows.")
            confirm.destroy()
        dialog.destroy()

    def pill(label, icon_names, handler):
        btn = Gtk.Button()
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        ic = _icon(Gtk, icon_names, 14)
        if ic:
            row.pack_start(ic, False, False, 0)
        row.pack_start(Gtk.Label(label=label), False, False, 0)
        btn.add(row)
        btn.connect("clicked", handler)
        return btn

    controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    controls.pack_start(pill("Diagnose",
                             ["system-search-symbolic", "edit-find-symbolic"],
                             on_diagnose), False, False, 0)
    controls.pack_start(pill("Memory",
                             ["document-open-recent-symbolic",
                              "folder-symbolic"], on_memory), False, False, 0)
    controls.pack_start(pill("Refresh",
                             ["view-refresh-symbolic"],
                             lambda _w: refresh_status()), False, False, 0)
    remember_check = Gtk.CheckButton(label="Remember")
    controls.pack_end(remember_check, False, False, 0)
    main_box.pack_start(controls, False, False, 0)

    input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    entry = Gtk.Entry(placeholder_text="Ask anything \u2014 try \u2018disk usage\u2019")
    entry.connect("activate", on_send)
    send_btn = Gtk.Button(label="Send")
    send_btn.get_style_context().add_class("send")
    send_btn.connect("clicked", on_send)
    input_row.pack_start(entry, True, True, 0)
    input_row.pack_start(send_btn, False, False, 0)
    main_box.pack_start(input_row, False, False, 0)

    refresh_status()
    append("system", "Namaste. Local engine answers when installed; "
                     "system questions work through safe read-only tools. "
                     "No engine, honest error \u2014 never a made-up answer.")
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
