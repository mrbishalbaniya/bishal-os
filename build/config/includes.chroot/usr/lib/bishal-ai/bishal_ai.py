#!/usr/bin/env python3
"""Bishal OS local AI engine (Phase 1 skeleton, advisory only).

No model weights bundled. Inference via llama-server (llama.cpp)
on 127.0.0.1 when installed+running; otherwise honest error.
"""
import hashlib, json, os, sys, urllib.request

MODELS = [
    # Curated placeholders: sha256 MUST be filled from the official
    # release before any download is allowed (manager refuses empty).
    {"id": "small-1b", "tier": "small", "params_b": 1.0, "quant": "Q4_K_M",
     "approx_mb": 700, "licence": "VERIFY-PER-MODEL", "url": "", "sha256": ""},
    {"id": "medium-3b", "tier": "medium", "params_b": 3.0, "quant": "Q4_K_M",
     "approx_mb": 2000, "licence": "VERIFY-PER-MODEL", "url": "", "sha256": ""},
    {"id": "large-7b", "tier": "large", "params_b": 7.0, "quant": "Q4_K_M",
     "approx_mb": 4200, "licence": "VERIFY-PER-MODEL", "url": "", "sha256": ""},
]
SERVER = os.environ.get("BISHAL_AI_SERVER", "http://127.0.0.1:8080")
MODEL_DIR = os.environ.get("BISHAL_AI_MODELS", os.path.expanduser("~/.local/share/bishal-ai/models"))
CAP_MB = int(os.environ.get("BISHAL_AI_CAP_MB", "8192"))

def hardware():
    mem_kb = 0
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal:"):
                mem_kb = int(line.split()[1])
    except OSError:
        pass
    return {"ram_mb": mem_kb // 1024, "cpus": os.cpu_count() or 1,
            "gpu": os.path.exists("/dev/dri/card0")}

def route(ram_mb, task="simple"):
    """Router: cap model at 60% of RAM (resource budget doc 09)."""
    budget = ram_mb * 0.6
    tiers = {"simple": "small", "code": "medium", "complex": "large"}
    want = tiers.get(task, "small")
    order = ["small", "medium", "large"]
    for tier in reversed(order[: order.index(want) + 1]):
        m = next(x for x in MODELS if x["tier"] == tier)
        if m["approx_mb"] * 1.4 <= budget:  # weights + KV/runtime headroom
            return m
    return None

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def download(model, accept_licence=False):
    if not model["url"] or not model["sha256"]:
        raise SystemExit(f"refusing: {model['id']} has no pinned URL+SHA-256 yet")
    if not accept_licence:
        raise SystemExit(f"licence {model['licence']}: re-run with --accept-licence")
    os.makedirs(MODEL_DIR, exist_ok=True)
    used = sum(os.path.getsize(os.path.join(MODEL_DIR, f))
               for f in os.listdir(MODEL_DIR)) // (1 << 20)
    if used + model["approx_mb"] > CAP_MB:
        raise SystemExit(f"storage cap {CAP_MB} MB would be exceeded")
    dest = os.path.join(MODEL_DIR, model["id"] + ".gguf")
    urllib.request.urlretrieve(model["url"], dest + ".part")
    if sha256_file(dest + ".part") != model["sha256"]:
        os.unlink(dest + ".part")
        raise SystemExit("checksum mismatch, download deleted")
    os.rename(dest + ".part", dest)
    return dest

def ask(prompt):
    req = urllib.request.Request(
        SERVER + "/completion",
        data=json.dumps({"prompt": prompt, "n_predict": 256}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r).get("content", "")
    except OSError as e:
        raise SystemExit(f"llama-server not reachable at {SERVER}: {e}. "
                         "Engine not installed/running; no fake answer.")

def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print("bishal-ai hardware|route [simple|code|complex]|models|"
              "download <id> --accept-licence|ask <prompt...>"); return 0
    cmd = argv[0]
    if cmd == "hardware":
        print(json.dumps(hardware()))
    elif cmd == "route":
        hw = hardware(); m = route(hw["ram_mb"], argv[1] if len(argv) > 1 else "simple")
        print(json.dumps({"hardware": hw, "model": m}))
    elif cmd == "models":
        for m in MODELS: print(json.dumps(m))
    elif cmd == "download":
        m = next((x for x in MODELS if x["id"] == argv[1]), None)
        if not m: raise SystemExit("unknown model")
        print(download(m, "--accept-licence" in argv))
    elif cmd == "ask":
        print(ask(" ".join(argv[1:])))
    else:
        raise SystemExit(f"unknown command {cmd}")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
