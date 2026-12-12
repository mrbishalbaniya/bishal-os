import socket, json, sys, time
KEYMAP = {}
for c in "abcdefghijklmnopqrstuvwxyz0123456789":
    KEYMAP[c] = c
KEYMAP.update({" ": "spc", "-": "minus", "_": "shift-minus", ".": "dot", "/": "slash", ":": "shift-semicolon", ";": "semicolon", "=": "equal", "+": "shift-equal", "'": "apostrophe", '"': "shift-apostrophe", ",": "comma", "<": "shift-comma", ">": "shift-dot", "?": "shift-slash", "!": "shift-1", "@": "shift-2", "#": "shift-3", "$": "shift-4", "%": "shift-5", "^": "shift-6", "&": "shift-7", "*": "shift-8", "(": "shift-9", ")": "shift-0", "[": "bracket_left", "]": "bracket_right", "{": "shift-bracket_left", "}": "shift-bracket_right", "\\": "backslash", "|": "shift-backslash", "`": "grave_accent", "~": "shift-grave_accent"})
def qcode_for(ch):
    if ch.isupper():
        return "shift-" + ch.lower()
    return KEYMAP.get(ch, ch)
def main():
    sock_path = sys.argv[1]
    text = " ".join(sys.argv[2:])
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); s.connect(sock_path); f = s.makefile('rw')
    f.readline()
    def cmd(o):
        f.write(json.dumps(o)+"\n"); f.flush(); return f.readline()
    cmd({"execute":"qmp_capabilities"})
    for ch in text:
        if ch == "\n":
            cmd({"execute":"send-key","arguments":{"keys":[{"type":"qcode","data":"ret"}]}})
        else:
            qc = qcode_for(ch)
            keys = [{"type":"qcode","data":p} for p in qc.split("-")]
            cmd({"execute":"send-key","arguments":{"keys":keys}})
        time.sleep(0.05)
    s.close()
main()
