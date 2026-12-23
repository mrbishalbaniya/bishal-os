"""Sagarmatha AI model manager: RAM-aware load/unload scheduling.

Heavy models (chat/ASR/TTS/vision) must not all sit in RAM on a
2-8 GB machine. This registry tracks which roles are resident,
their estimated footprint and last use; acquire() unloads idle
roles when memory is short, sweep() unloads roles idle past the
timeout, and status() reports real /proc/meminfo figures.
State persists in the user data dir so CLI/GUI agree.
"""
import json, os, threading, time
from contextlib import contextmanager

RESERVE_MB = 512          # keep this much RAM free for the desktop
IDLE_UNLOAD_S = 600       # unload a role after 10 idle minutes
ROLES = {                 # estimated resident footprint, MB
    "chat": 1200, "asr": 600, "tts": 400, "vision": 900,
}
_lock = threading.Lock()

def _state_path():
    base = os.environ.get("SAGARMATHA_DATA") or os.path.join(
        os.path.expanduser("~"), ".local", "share", "sagarmatha-ai")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "model-manager.json")

def memory():
    """Real memory figures from /proc/meminfo (MB)."""
    info = {}
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                k, _, rest = line.partition(":")
                if k in ("MemTotal", "MemAvailable", "SwapTotal",
                         "SwapFree"):
                    info[k] = int(rest.split()[0]) // 1024
    except OSError:
        pass
    return {"total_mb": info.get("MemTotal"),
            "available_mb": info.get("MemAvailable"),
            "swap_free_mb": info.get("SwapFree")}

def _load():
    try:
        with open(_state_path()) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"resident": {}}

def _save(state):
    tmp = _state_path() + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh)
    os.replace(tmp, _state_path())

def resident():
    return _load()["resident"]

def plan(role, available_mb=None):
    """Decide load/unload for role. Returns dict with action and
    which idle roles would be unloaded to make room."""
    if role not in ROLES:
        raise ValueError(f"unknown model role: {role}")
    mem = memory()
    avail = mem["available_mb"] if available_mb is None else available_mb
    state = _load()["resident"]
    if role in state:
        return {"role": role, "action": "already-resident",
                "unload": [], "available_mb": avail,
                "needed_mb": ROLES[role]}
    unload = []
    if avail is not None and avail - ROLES[role] < RESERVE_MB:
        # Unload least-recently-used idle roles until it fits.
        idle = sorted((r for r in state if not state[r].get("busy")),
                      key=lambda r: state[r].get("last_used", 0))
        freed = 0
        for r in idle:
            if avail + freed - ROLES[role] >= RESERVE_MB:
                break
            unload.append(r)
            freed += ROLES.get(r, 0)
        if avail + freed - ROLES[role] < RESERVE_MB:
            return {"role": role, "action": "insufficient-ram",
                    "unload": unload, "available_mb": avail,
                    "needed_mb": ROLES[role],
                    "note": "free RAM below reserve even after "
                            "unloading idle models; load anyway "
                            "only on explicit user request"}
    return {"role": role, "action": "load", "unload": unload,
            "available_mb": avail, "needed_mb": ROLES[role]}

def acquire(role, force=False):
    """Mark role resident, unloading idle roles if RAM is short.
    Returns the plan; raises MemoryError if it cannot fit and
    force is False."""
    with _lock:
        p = plan(role)
        if p["action"] == "insufficient-ram" and not force:
            raise MemoryError(
                f"not enough RAM for {role}: available "
                f"{p['available_mb']} MB, needs ~{p['needed_mb']} MB "
                f"+ {RESERVE_MB} MB reserve")
        state = _load()
        for r in p["unload"]:
            state["resident"].pop(r, None)
        state["resident"][role] = {"since": time.time(),
                                    "last_used": time.time(),
                                    "busy": True,
                                    "est_mb": ROLES[role]}
        _save(state)
        return p

def release(role):
    with _lock:
        state = _load()
        if role in state["resident"]:
            state["resident"][role]["busy"] = False
            state["resident"][role]["last_used"] = time.time()
            _save(state)

def unload(role):
    with _lock:
        state = _load()
        gone = state["resident"].pop(role, None) is not None
        _save(state)
        return gone

def sweep(idle_s=IDLE_UNLOAD_S, now=None):
    """Unload roles idle longer than idle_s. Returns unloaded list."""
    now = time.time() if now is None else now
    with _lock:
        state = _load()
        gone = [r for r, v in state["resident"].items()
                if not v.get("busy")
                and now - v.get("last_used", 0) > idle_s]
        for r in gone:
            del state["resident"][r]
        if gone:
            _save(state)
        return gone

@contextmanager
def using(role, force=False):
    acquire(role, force=force)
    try:
        yield
    finally:
        release(role)

def status():
    sweep()
    return {"memory": memory(), "reserve_mb": RESERVE_MB,
            "idle_unload_s": IDLE_UNLOAD_S,
            "roles": {r: {"est_mb": ROLES[r],
                          "resident": r in resident()}
                      for r in ROLES},
            "resident": resident()}
