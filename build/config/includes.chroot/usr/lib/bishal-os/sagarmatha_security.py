"""Sagarmatha Security Center core: read-only status, previews, scans.

Safety contract:
- No shell execution anywhere; every external tool is an argv list.
- Firewall changes are PREVIEW ONLY here (exact commands + rollback);
  applying them is a deliberate root action by the user.
- Scans report findings; nothing is auto-deleted. Quarantine moves a
  file into a manifest-tracked store and can restore it.
- No security score: status is evidence lines, not a number.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import time

KNOWN_PORTS = {
    22: "SSH remote login", 25: "SMTP mail", 53: "DNS",
    80: "HTTP web", 443: "HTTPS web", 631: "CUPS printing",
    3306: "MySQL/MariaDB database", 5432: "PostgreSQL database",
    6379: "Redis", 8080: "HTTP alternate/web app",
    27017: "MongoDB database",
}


class SecurityError(Exception):
    pass


def _run(argv, timeout=30):
    try:
        p = subprocess.run(argv, shell=False, capture_output=True,
                           text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def user_dir():
    d = os.path.join(os.path.expanduser("~"), ".local", "share",
                     "bishal-os", "security")
    os.makedirs(d, exist_ok=True)
    return d


def _audit(event, detail):
    path = os.path.join(user_dir(), "history.jsonl")
    rec = {"ts": int(time.time()), "event": event, "detail": detail}
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def history(limit=20):
    path = os.path.join(user_dir(), "history.jsonl")
    if not os.path.exists(path):
        return []
    rows = [json.loads(x) for x in open(path) if x.strip()]
    return rows[-limit:]


# --- parsers (pure, unit-tested) -------------------------------------------

def parse_ss(text):
    """ss -tuln output -> listening sockets."""
    out = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0] not in ("tcp", "udp"):
            continue
        local = parts[4]
        m = re.search(r":(\d+)$", local)
        if not m:
            continue
        out.append({"proto": parts[0], "state": parts[1],
                    "address": local, "port": int(m.group(1)),
                    "service": KNOWN_PORTS.get(int(m.group(1)),
                                               "unknown")})
    return out


def parse_apt_upgradable(text):
    """apt list --upgradable -> packages, flagging security origin."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^(\S+)/(\S+) (\S+) \S+ \[upgradable from: (\S+)\]",
                     line.strip())
        if m:
            out.append({"package": m.group(1), "suite": m.group(2),
                        "candidate": m.group(3), "installed": m.group(4),
                        "security": "security" in m.group(2)})
    return out


def parse_auth_failures(text):
    """auth.log text -> failed-login summary (counts only, no secrets)."""
    users, ips, total = {}, {}, 0
    for line in text.splitlines():
        if "Failed password" not in line and \
                "authentication failure" not in line:
            continue
        total += 1
        m = re.search(r"for (?:invalid user )?(\S+) from (\S+)", line)
        if m:
            users[m.group(1)] = users.get(m.group(1), 0) + 1
            ips[m.group(2)] = ips.get(m.group(2), 0) + 1
    return {"total": total, "users": users, "ips": ips}


def parse_ufw_conf(text):
    enabled = bool(re.search(r"^ENABLED=yes", text, re.M))
    return {"enabled_in_config": enabled}


# --- status collectors (read-only) -----------------------------------------

def firewall_status():
    conf = ""
    try:
        conf = open("/etc/ufw/ufw.conf").read()
    except OSError:
        pass
    info = parse_ufw_conf(conf)
    info["ufw_installed"] = shutil.which("ufw") is not None
    info["nft_installed"] = shutil.which("nft") is not None
    if info["ufw_installed"] and os.geteuid() == 0:
        _, out = _run(["ufw", "status", "verbose"])
        info["active"] = "Status: active" in out
        info["detail"] = out.strip().splitlines()[:6]
    else:
        info["active"] = None
        info["note"] = ("live ufw status needs root; config file "
                        "checked instead")
    return info


def firewall_preview(action, port, proto="tcp"):
    if action not in ("allow", "deny", "limit"):
        raise SecurityError("action must be allow|deny|limit")
    if proto not in ("tcp", "udp"):
        raise SecurityError("proto must be tcp|udp")
    try:
        port = int(port)
    except (TypeError, ValueError):
        raise SecurityError("port must be a number")
    if not 1 <= port <= 65535:
        raise SecurityError("port out of range 1-65535")
    svc = KNOWN_PORTS.get(port, "unknown service")
    return {
        "preview_only": True,
        "meaning": f"{action} inbound {proto}/{port} ({svc})",
        "apply_commands": [f"sudo ufw {action} {port}/{proto}",
                           "sudo ufw status verbose"],
        "rollback_commands": [f"sudo ufw delete {action} {port}/{proto}"],
        "warning": ("Opening a port exposes that service to the "
                    "network. This tool does not apply the change."),
    }


def apparmor_status():
    enabled = None
    try:
        enabled = open(
            "/sys/module/apparmor/parameters/enabled").read().strip()
    except OSError:
        pass
    info = {"kernel_enabled": enabled == "Y",
            "aa_status_installed": shutil.which("aa-status") is not None}
    if info["aa_status_installed"]:
        _, out = _run(["aa-status"])
        for key, pat in (("profiles_loaded",
                          r"(\d+) profiles are loaded"),
                         ("processes_enforce",
                          r"(\d+) processes are in enforce")):
            m = re.search(pat, out)
            info[key] = int(m.group(1)) if m else None
    return info


def listening_ports():
    if not shutil.which("ss"):
        return {"error": "ss (iproute2) not installed", "ports": []}
    _, out = _run(["ss", "-tuln"])
    ports = parse_ss(out)
    return {"ports": ports,
            "exposed": [p for p in ports
                        if not p["address"].startswith(
                            ("127.", "[::1]"))]}


def updates_check():
    """apt simulation only: never installs, never needs root to list."""
    if not shutil.which("apt"):
        return {"error": "apt not found"}
    _, out = _run(["apt", "list", "--upgradable"], timeout=60)
    pkgs = parse_apt_upgradable(out)
    return {"upgradable": pkgs,
            "security_count": sum(1 for p in pkgs if p["security"]),
            "reboot_required": os.path.exists(
                "/var/run/reboot-required"),
            "note": ("based on local apt lists; run 'sudo apt update' "
                     "for fresh data. Nothing was installed.")}


def auth_summary(path="/var/log/auth.log"):
    try:
        text = open(path, errors="ignore").read()
    except OSError:
        return {"error": f"{path} not readable (needs adm group/root)",
                "total": None}
    return parse_auth_failures(text)


def scanner_status():
    out = {}
    for name, argv in (("clamav", ["clamscan", "--version"]),
                       ("rkhunter", ["rkhunter", "--version"]),
                       ("yara", ["yara", "--version"]),
                       ("chkrootkit", ["chkrootkit", "-V"]),
                       ("fail2ban", ["fail2ban-client", "--version"]),
                       ("auditd", ["auditctl", "--version"])):
        if shutil.which(argv[0]):
            _, text = _run(argv, timeout=15)
            out[name] = {"installed": True,
                         "version": text.strip().splitlines()[0][:80]
                         if text.strip() else "unknown"}
        else:
            out[name] = {"installed": False,
                         "note": "Full edition package, not present"}
    return out


def status():
    return {"firewall": firewall_status(),
            "apparmor": apparmor_status(),
            "ports": listening_ports(),
            "updates": updates_check(),
            "auth": auth_summary(),
            "scanners": scanner_status(),
            "note": "evidence only; no security score is claimed"}


# --- scanning + quarantine --------------------------------------------------

def _home_confined(path):
    home = os.path.realpath(os.path.expanduser("~"))
    real = os.path.realpath(os.path.expanduser(path))
    if real != home and not real.startswith(home + os.sep):
        raise SecurityError("path must be inside your home directory")
    return real


def scan(path, tool="clamav"):
    target = _home_confined(path)
    if not os.path.exists(target):
        raise SecurityError("path does not exist")
    if tool == "clamav":
        if not shutil.which("clamscan"):
            return {"tool": tool, "error":
                    "clamscan not installed (Full edition); no scan ran"}
        rc, out = _run(["clamscan", "--no-summary", "-r", target],
                       timeout=900)
        infected = [x for x in out.splitlines() if x.endswith("FOUND")]
        result = {"tool": tool, "target": target,
                  "infected": infected,
                  "clean": rc == 0 and not infected,
                  "note": "findings are reported, never auto-deleted"}
    elif tool == "yara":
        rules = "/usr/share/bishal-os/security/malware/rules.yar"
        if not shutil.which("yara"):
            return {"tool": tool, "error":
                    "yara not installed (Full edition); no scan ran"}
        if not os.path.exists(rules):
            return {"tool": tool, "error":
                    "no bundled YARA rules; supply reviewed rules first"}
        rc, out = _run(["yara", "-r", rules, target], timeout=300)
        result = {"tool": tool, "target": target,
                  "matches": out.strip().splitlines() if out.strip()
                  else []}
    else:
        raise SecurityError("tool must be clamav|yara")
    _audit("scan", {"tool": tool, "target": target,
                    "findings": len(result.get("infected",
                                               result.get("matches",
                                                          [])))})
    return result


def _quarantine_dir():
    d = os.path.join(user_dir(), "quarantine")
    os.makedirs(d, exist_ok=True)
    return d


def _manifest():
    path = os.path.join(_quarantine_dir(), "manifest.json")
    if os.path.exists(path):
        return json.load(open(path))
    return []


def _save_manifest(rows):
    path = os.path.join(_quarantine_dir(), "manifest.json")
    with open(path, "w") as f:
        json.dump(rows, f, indent=2)


def quarantine_add(path, confirmed=False):
    if not confirmed:
        raise SecurityError("quarantine moves the file; re-run with "
                            "--yes after preview")
    src = _home_confined(path)
    if not os.path.isfile(src):
        raise SecurityError("only regular files can be quarantined")
    digest = hashlib.sha256(open(src, "rb").read()).hexdigest()
    qid = digest[:12]
    dest = os.path.join(_quarantine_dir(), qid + ".bin")
    if os.path.exists(dest):
        raise SecurityError("already quarantined: " + qid)
    shutil.move(src, dest)
    os.chmod(dest, 0o600)
    rows = _manifest()
    rows.append({"id": qid, "original": src, "sha256": digest,
                 "ts": int(time.time())})
    _save_manifest(rows)
    _audit("quarantine-add", {"id": qid, "original": src})
    return {"id": qid, "original": src, "sha256": digest,
            "note": "moved, not deleted; restore with quarantine "
                    "restore " + qid}


def quarantine_list():
    return _manifest()


def quarantine_restore(qid, confirmed=False):
    if not confirmed:
        raise SecurityError("restore needs --yes")
    if not re.fullmatch(r"[0-9a-f]{12}", qid or ""):
        raise SecurityError("invalid quarantine id")
    rows = _manifest()
    row = next((r for r in rows if r["id"] == qid), None)
    if not row:
        raise SecurityError("unknown quarantine id")
    dest = row["original"]
    if os.path.exists(dest):
        raise SecurityError("original path exists again; not "
                            "overwriting")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(os.path.join(_quarantine_dir(), qid + ".bin"), dest)
    _save_manifest([r for r in rows if r["id"] != qid])
    _audit("quarantine-restore", {"id": qid, "original": dest})
    return {"restored": dest, "id": qid}


# --- deterministic analyst ---------------------------------------------------

def explain(topic, lang="en"):
    t = (topic or "").lower()
    if re.search(r"\bport\s*(\d+)\b", t):
        port = int(re.search(r"\bport\s*(\d+)\b", t).group(1))
        svc = KNOWN_PORTS.get(port, "an unknown service")
        return (f"Port {port} is normally {svc}. Check who listens "
                f"with: sagarmatha-security ports. A listening port "
                f"is only a risk if the service is exposed beyond "
                f"localhost and unpatched.")
    if "apparmor" in t or "एपआर्मर" in t:
        return ("AppArmor confines programs with per-app profiles. "
                "Enforce mode blocks violations; complain mode only "
                "logs. Check: sagarmatha-security apparmor.")
    if "firewall" in t or "ufw" in t or "फायरवाल" in t:
        return ("Bishal OS default: deny incoming, allow outgoing "
                "(ufw). Preview any change first: "
                "sagarmatha-security firewall preview allow 22 tcp. "
                "Nothing is applied without your root command.")
    if "cve" in t:
        return ("A CVE only matters if the installed package version "
                "is affected and no Debian fix is installed. Check "
                "real exposure with: sagarmatha-security updates "
                "(security-origin packages with versions).")
    if "secure" in t or "सुरक्षित" in t:
        return ("No tool can promise absolute security. Run "
                "sagarmatha-security status and read the evidence: "
                "firewall, AppArmor, exposed ports, security "
                "updates, failed logins.")
    return ("Try: explain port 22 | explain apparmor | explain "
            "firewall | explain cve | explain secure")
