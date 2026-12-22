#!/usr/bin/env python3
"""Minimal QMP helper for the CI install gate.

Usage:
  qmp_shot.py <qmp.sock> shot <path.png>
  qmp_shot.py <qmp.sock> type <text>     (\\n = enter, \\t = tab)
  qmp_shot.py <qmp.sock> key <qcode> [...]
  qmp_shot.py <qmp.sock> click <x-frac> <y-frac>  (needs usb-tablet)
  qmp_shot.py <qmp.sock> alive
"""
import json
import os
import socket
import sys
import time

KEYMAP = {c: c for c in "abcdefghijklmnopqrstuvwxyz0123456789"}
KEYMAP.update({
    " ": "spc", "-": "minus", "_": "shift-minus", ".": "dot",
    "/": "slash", ":": "shift-semicolon", ";": "semicolon",
    "=": "equal", "+": "shift-equal", "'": "apostrophe",
    '"': "shift-apostrophe", ",": "comma", "<": "shift-comma",
    ">": "shift-dot", "?": "shift-slash", "!": "shift-1",
    "@": "shift-2", "#": "shift-3", "$": "shift-4",
    "%": "shift-5", "^": "shift-6", "&": "shift-7",
    "*": "shift-8", "(": "shift-9", ")": "shift-0",
    "[": "bracket_left", "]": "bracket_right",
    "{": "shift-bracket_left", "}": "shift-bracket_right",
    "\\": "backslash", "|": "shift-backslash",
    "`": "grave_accent", "~": "shift-grave_accent",
})


def connect(sock_path):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(sock_path)
    f = s.makefile("rw")
    f.readline()  # greeting

    def cmd(obj):
        f.write(json.dumps(obj) + "\n")
        f.flush()
        while True:
            line = f.readline()
            if not line:
                raise IOError("QMP closed")
            d = json.loads(line)
            if "return" in d or "error" in d:
                return d

    cmd({"execute": "qmp_capabilities"})
    return cmd


def parse_combo(combo):
    # "ctrl+a", "ctrl-a", "shift-minus" -> [modifier..., key]. A bare
    # "ctrl-a" sent as one qcode is invalid and QEMU rejects it --
    # that is why gate run 51121564496 never cleared the username
    # field and attempts accumulated "bishalbishalbishal".
    parts = combo.replace("+", "-").split("-")
    mods = []
    while len(parts) > 1 and parts[0] in ("ctrl", "shift", "alt"):
        mods.append(parts.pop(0))
    return mods + ["-".join(parts)]


def send_key(cmd, combo):
    keys = [{"type": "qcode", "data": p} for p in parse_combo(combo)]
    r = cmd({"execute": "send-key", "arguments": {"keys": keys}})
    if "error" in r:
        raise IOError(f"send-key {combo!r} rejected: {r['error']}")
    return r


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    sock_path, op = sys.argv[1], sys.argv[2]
    cmd = connect(sock_path)
    if op == "alive":
        r = cmd({"execute": "query-status"})
        print(r.get("return", r))
        return 0
    if op == "shot":
        path = os.path.abspath(sys.argv[3])
        r = cmd({"execute": "screendump",
                 "arguments": {"filename": path, "format": "png"}})
        if "error" in r:  # older QEMU: ppm fallback, caller converts
            r = cmd({"execute": "screendump",
                     "arguments": {"filename": path + ".ppm"}})
        print("shot", path, "error" if "error" in r else "ok")
        return 1 if "error" in r else 0
    if op == "key":
        for combo in sys.argv[3:]:
            send_key(cmd, combo)
            time.sleep(0.15)
        return 0
    if op == "click":
        # Absolute pointer via usb-tablet: fractions of the screen,
        # QMP abs axes run 0..32767. Used to focus the greeter's
        # username field before typing (run 51052434457 typed the
        # password into it because it already had focus).
        x = int(float(sys.argv[3]) * 32767)
        y = int(float(sys.argv[4]) * 32767)
        events = [{"type": "abs", "data": {"axis": "x", "value": x}},
                  {"type": "abs", "data": {"axis": "y", "value": y}}]
        cmd({"execute": "input-send-event",
             "arguments": {"events": events}})
        time.sleep(0.3)
        for down in (True, False):
            cmd({"execute": "input-send-event", "arguments": {"events": [
                {"type": "btn",
                 "data": {"button": "left", "down": down}}]}})
            time.sleep(0.2)
        return 0
    if op == "type":
        for ch in sys.argv[3].replace("\\n", "\n").replace("\\t", "\t"):
            if ch == "\n":
                send_key(cmd, "ret")
            elif ch == "\t":
                send_key(cmd, "tab")
            elif ch.isupper():
                send_key(cmd, "shift-" + ch.lower())
            elif ch in KEYMAP:
                send_key(cmd, KEYMAP[ch])
            time.sleep(0.08)
        return 0
    print("unknown op", op)
    return 2


if __name__ == "__main__":
    sys.exit(main())
