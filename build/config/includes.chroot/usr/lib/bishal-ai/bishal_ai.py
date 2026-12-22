#!/usr/bin/env python3
"""Bishal OS local AI engine (Phase 1, advisory only).

No model weights bundled. Inference via llama-server (llama.cpp)
on 127.0.0.1 when installed+running; otherwise honest error.
"""
import hashlib, json, os, sys, urllib.request

# Public branding: Sagarmatha Lite / Standard / Pro. Internal ids and
# download URLs stay stable for installed files; upstream attribution
# lives in docs/engineering/THIRD-PARTY-LICENSES.md only.
MODELS = [
    # Pinned 2026-12-21 (lfs sha256 + X-Linked-ETag cross-checked).
    {"id": "qwen2.5-0.5b", "name": "Sagarmatha Lite", "tier": "small", "params_b": 0.5, "quant": "Q4_K_M",
     "approx_mb": 469, "licence": "Apache-2.0",
     "url": "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf",
     "sha256": "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"},
    {"id": "qwen2.5-1.5b", "name": "Sagarmatha Standard", "tier": "medium", "params_b": 1.5, "quant": "Q4_K_M",
     "approx_mb": 1066, "licence": "Apache-2.0",
     "url": "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf",
     "sha256": "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"},
    # Large tier (2026-12-22 research): strongest Apache-2.0 model
    # that fits an 8 GB PC offline. Alternatives rejected on licence
    # (non-commercial / community / gated custom terms).
    # Math: 2,497,281,120 B weights + KV ctx4096 q8 ~0.3 GB +
    # runtime ~0.3 GB = ~3.1 GB; router cap 60% of 8 GB = 4.8 GB.
    # Pin: GGUF build, HF LFS sha256 checked.
    {"id": "qwen3-4b-instruct-2507", "name": "Sagarmatha Pro", "tier": "large", "params_b": 4.0,
     "quant": "Q4_K_M", "approx_mb": 2382, "licence": "Apache-2.0",
     "url": "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
     "sha256": "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"},
]
def display_name(model_id):
    """Public Sagarmatha name for an internal model id/tier."""
    for m in MODELS:
        if model_id in (m["id"], m["tier"]):
            return m["name"]
    return "Sagarmatha AI"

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
        if m["url"] and m["sha256"] and m["approx_mb"] * 1.4 <= budget:  # weights + KV/runtime headroom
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

def ask_chat(system, messages):
    """Chat-template inference (instruct model). Raw /completion made
    the small model ignore instructions and hallucinate (Everest ->
    'Gangkha', 2026-12-22); /v1/chat/completions applies the model
    template. Low temperature + repeat penalty for factual answers."""
    msgs = [{"role": "system", "content": system}]
    for m in messages:
        msgs.append({"role": m["role"], "content": m["content"]})
    req = urllib.request.Request(
        SERVER + "/v1/chat/completions",
        data=json.dumps({"messages": msgs, "max_tokens": 256,
                         "temperature": 0.2, "top_p": 0.9, "cache_prompt": True,
                         "repeat_penalty": 1.1}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.load(r)
    except OSError as e:
        raise SystemExit(f"llama-server not reachable at {SERVER}: {e}. "
                         "Engine not installed/running; no fake answer.")
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError):
        raise SystemExit(f"unexpected llama-server reply: {str(data)[:200]}")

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
        for m in MODELS:
            print(json.dumps({"name": m["name"], "tier": m["tier"],
                              "approx_mb": m["approx_mb"],
                              "licence": m["licence"]}))
    elif cmd == "download":
        m = next((x for x in MODELS if argv[1] in
                  (x["id"], x["tier"], x["name"].split()[-1].lower())), None)
        if not m: raise SystemExit("unknown model")
        print(download(m, "--accept-licence" in argv))
    elif cmd == "ask":
        print(ask(" ".join(argv[1:])))
    else:
        raise SystemExit(f"unknown command {cmd}")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))


def ask_tools(system, messages, tools):
    """Native tool calling via llama-server --jinja (<tool_call>
    format parsed server-side into tool_calls). Returns the raw
    assistant message dict {content, tool_calls}. cache_prompt reuses
    the KV prefix across agent steps — the main speed win on CPU."""
    msgs = [{"role": "system", "content": system}] + list(messages)
    body = {"messages": msgs, "max_tokens": 384, "temperature": 0.1,
            "top_p": 0.9, "repeat_penalty": 1.1,
            "cache_prompt": True}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    req = urllib.request.Request(
        SERVER + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.load(r)
    except OSError as e:
        raise SystemExit(f"llama-server not reachable at {SERVER}: {e}. "
                         "Engine not installed/running; no fake answer.")
    try:
        msg = data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        raise SystemExit(f"unexpected llama-server reply: {str(data)[:200]}")
    calls = []
    for c in msg.get("tool_calls") or []:
        fn = c.get("function") or {}
        calls.append({"name": fn.get("name", ""),
                      "arguments": fn.get("arguments") or {}})
    return {"content": (msg.get("content") or "").strip(),
            "tool_calls": calls}
