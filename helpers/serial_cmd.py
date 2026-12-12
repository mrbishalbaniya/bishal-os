import socket, sys, time, re
wait = float(sys.argv[1])
cmds = sys.argv[2:]
s = socket.socket(); s.settimeout(15); s.connect(('127.0.0.1', 4444))
s.settimeout(2)
buf = b""
try:
    while True:
        d = s.recv(65536)
        if not d: break
        buf += d
except socket.timeout:
    pass
for c in cmds:
    s.sendall(c.encode() + b"\n")
    time.sleep(wait)
s.settimeout(5)
out = buf
try:
    while True:
        d = s.recv(65536)
        if not d: break
        out += d
except socket.timeout:
    pass
out = re.sub(rb'\xff[\xfb\xfc\xfd\xfe][\x00-\xff]', b'', out)
print(out.decode(errors='replace'))
s.close()
