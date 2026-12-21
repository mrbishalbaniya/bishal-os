#!/usr/bin/env python3
"""Sagarmatha Software Center: real APT/dpkg metadata, safe previews.

Install/remove execute only via pkexec apt-get with explicit yes.
Essential packages are protected. No ratings/reviews are fabricated.
"""
import hashlib, json, os, re, shutil, subprocess, time

PKG_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{1,}$")
PROTECTED = {"apt", "dpkg", "systemd", "libc6", "bash", "coreutils",
             "linux-image-amd64", "grub-pc", "grub-efi-amd64",
             "init", "util-linux", "login", "passwd", "sudo"}
CATEGORIES = {
    "development": ["git", "python3", "gcc", "codeblocks", "geany"],
    "education": ["libreoffice", "gcompris-qt", "anki"],
    "internet": ["firefox-esr", "chromium", "thunderbird"],
    "multimedia": ["vlc", "mpv", "audacity", "obs-studio"],
    "graphics": ["gimp", "inkscape", "krita", "blender"],
    "productivity": ["libreoffice-writer", "libreoffice-calc", "evince"],
    "games": ["supertuxkart", "aisleriot", "gnome-mahjongg"],
    "utilities": ["htop", "file-roller", "gparted", "bleachbit"],
    "security": ["clamav", "ufw", "keepassxc", "wireshark"],
    "system": ["synaptic", "xfce4-taskmanager", "baobab"],
}


class SoftwareError(Exception):
    pass


def _run(argv, timeout=60):
    return subprocess.run(argv, capture_output=True, text=True,
                          timeout=timeout, shell=False)


def validate_package(name):
    if not PKG_RE.match(name or ""):
        raise SoftwareError("invalid package name: %r" % name)
    return name


def parse_search(text, limit=30):
    out = []
    for line in text.splitlines():
        if " - " in line:
            name, desc = line.split(" - ", 1)
            if PKG_RE.match(name.strip()):
                out.append({"package": name.strip(),
                            "description": desc.strip(),
                            "source": "apt"})
        if len(out) >= limit:
            break
    return out


def search(query, limit=30):
    if not query or len(query) > 80:
        raise SoftwareError("invalid search query")
    r = _run(["apt-cache", "search", "--names-only", query])
    return parse_search(r.stdout, limit)


def parse_show(text):
    fields, key = {}, None
    for line in text.splitlines():
        if line and not line[0].isspace() and ": " in line:
            key, val = line.split(": ", 1)
            fields.setdefault(key, val)
        elif key == "Description-en" and line.startswith(" "):
            fields[key] += "\n" + line.strip()
    return fields


def parse_policy(text):
    cand = inst = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("Installed:"):
            inst = s.split(":", 1)[1].strip()
        elif s.startswith("Candidate:"):
            cand = s.split(":", 1)[1].strip()
    return {"installed_candidate": inst, "candidate": cand}


def installed_info(name):
    r = _run(["dpkg-query", "-W", "-f",
              "${Status}\t${Version}\t${Essential}\t${Priority}\n",
              name])
    if r.returncode != 0:
        return {"installed": False}
    parts = r.stdout.strip().split("\t")
    while len(parts) < 4:
        parts.append("")
    return {"installed": "install ok installed" in parts[0],
            "version": parts[1], "essential": parts[2] == "yes",
            "priority": parts[3]}


def show(name):
    validate_package(name)
    r = _run(["apt-cache", "show", name])
    if r.returncode != 0 or not r.stdout.strip():
        raise SoftwareError("package not found in APT metadata: " + name)
    f = parse_show(r.stdout)
    pol = parse_policy(_run(["apt-cache", "policy", name]).stdout)
    return {"package": name, "version": f.get("Version"),
            "architecture": f.get("Architecture"),
            "maintainer": f.get("Maintainer"),
            "homepage": f.get("Homepage"),
            "section": f.get("Section"),
            "depends": f.get("Depends"),
            "description": (f.get("Description-en") or "")[:1000],
            "size_bytes": int(f["Size"]) if f.get("Size", "").isdigit()
            else None,
            "installed": installed_info(name), "policy": pol,
            "source": "apt repositories",
            "ratings": None, "note": "No ratings/reviews are shown; "
            "Debian metadata does not provide them."}


def categories():
    return {k: [{"package": p, "installed": installed_info(p)["installed"]}
                for p in v] for k, v in CATEGORIES.items()}


def parse_simulation(text):
    install, remove, upgrade = [], [], []
    for line in text.splitlines():
        m = re.match(r"Inst (\S+)(?: \[([^\]]+)\])? \(([^ )]+)", line)
        if m:
            (upgrade if m.group(2) else install).append(
                {"package": m.group(1), "version": m.group(3)})
        m = re.match(r"Remv (\S+)", line)
        if m:
            remove.append({"package": m.group(1)})
    return {"install": install, "upgrade": upgrade, "remove": remove}


def preview(action, name):
    validate_package(name)
    if action not in ("install", "remove"):
        raise SoftwareError("action must be install or remove")
    if action == "remove":
        info = installed_info(name)
        if name in PROTECTED or info.get("essential"):
            raise SoftwareError(
                "protected essential package, removal refused: " + name)
    r = _run(["apt-get", "-s", action, name], timeout=120)
    sim = parse_simulation(r.stdout)
    bad = [x["package"] for x in sim["remove"]
           if x["package"] in PROTECTED]
    if bad:
        raise SoftwareError("simulation would remove protected: "
                            + ", ".join(bad))
    return {"action": action, "package": name, "simulation": sim,
            "returncode": r.returncode,
            "stderr_tail": r.stderr.strip().splitlines()[-3:],
            "signature_verification": "APT default (never disabled)",
            "execute_with": "sagarmatha-software %s %s --yes"
                            % (action, name)}


def _history_path():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser(
        "~/.local/share")
    return os.path.join(base, "bishal-os", "software-history.jsonl")


def record(event, detail):
    p = _history_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": int(time.time()), "event": event,
                             "detail": detail}) + "\n")
    os.chmod(p, 0o600)


def history(limit=50):
    p = _history_path()
    if not os.path.exists(p):
        return []
    rows = []
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    return rows[-limit:]


def execute(action, name, yes=False):
    pv = preview(action, name)
    if not yes:
        return {"executed": False, "preview": pv,
                "note": "confirmation required: add --yes"}
    if not shutil.which("pkexec"):
        raise SoftwareError("pkexec not installed; cannot elevate safely")
    r = _run(["pkexec", "apt-get", action, "-y", name], timeout=1800)
    record(action, {"package": name, "returncode": r.returncode})
    return {"executed": True, "action": action, "package": name,
            "returncode": r.returncode,
            "installed_now": installed_info(name),
            "stdout_tail": r.stdout.strip().splitlines()[-5:]}


def parse_upgradable(text):
    out = []
    for line in text.splitlines():
        m = re.match(r"(\S+)/(\S+) (\S+) (\S+) \[upgradable from: "
                     r"([^\]]+)\]", line)
        if m:
            out.append({"package": m.group(1), "suite": m.group(2),
                        "candidate": m.group(3), "arch": m.group(4),
                        "installed": m.group(5),
                        "security": "security" in m.group(2)})
    return out


def updates():
    r = _run(["apt", "list", "--upgradable"], timeout=120)
    pkgs = parse_upgradable(r.stdout)
    return {"count": len(pkgs),
            "security_count": sum(p["security"] for p in pkgs),
            "packages": pkgs[:100],
            "reboot_required": os.path.exists(
                "/var/run/reboot-required"),
            "note": "Run 'sudo apt update' first for fresh metadata; "
                    "nothing is installed automatically."}


def sources():
    files = ["/etc/apt/sources.list"]
    d = "/etc/apt/sources.list.d"
    if os.path.isdir(d):
        files += [os.path.join(d, f) for f in sorted(os.listdir(d))]
    out = []
    for path in files:
        try:
            text = open(path, encoding="utf-8").read()
        except OSError:
            continue
        for line in text.splitlines():
            s = line.strip()
            if s.startswith(("deb ", "deb-src ", "URIs:")):
                uri = next((w for w in s.split()
                            if w.startswith("http")), "")
                out.append({"file": path, "line": s, "uri": uri,
                            "third_party": bool(uri) and
                            "debian.org" not in uri})
    return out


def flatpak_status():
    if not shutil.which("flatpak"):
        return {"installed": False,
                "note": "Flatpak not installed; no remote is added "
                        "without user consent."}
    apps = _run(["flatpak", "list", "--app",
                 "--columns=application,version,origin"]).stdout
    remotes = _run(["flatpak", "remotes",
                    "--columns=name,url"]).stdout
    return {"installed": True,
            "apps": [dict(zip(("id", "version", "origin"),
                              l.split("\t")))
                     for l in apps.splitlines() if "\t" in l],
            "remotes": remotes.strip().splitlines()}


def appimages():
    found = []
    for base in ("~/Applications", "~/Downloads", "~/.local/bin"):
        d = os.path.expanduser(base)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.lower().endswith(".appimage"):
                p = os.path.join(d, f)
                found.append({"path": p, "size_bytes": os.path.getsize(p),
                              "executable": os.access(p, os.X_OK),
                              "sha256": hashlib.sha256(
                                  open(p, "rb").read()).hexdigest(),
                              "trust": "unverified third-party; "
                                       "check publisher checksum"})
    return found
