#!/usr/bin/env python3
"""100-prompt Nepali/tool evaluation harness for Sagarmatha tiers.

Scores quality (expected-keyword), tool JSON (expected tool name),
latency, tok/s and RAM delta against any OpenAI-compatible local
endpoint (llama-server). Stdlib only; --dry-run scores canned replies
so CI can verify the harness without a model.
"""
import argparse, json, re, sys, time, urllib.request
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent.parent / "eval" / "nepali_prompts.jsonl"
TOOL_HINT = ('If a tool is needed reply ONLY with JSON '
             '{"tool": "<name>", "args": {...}}. Tools: date.today, calc.eval, '
             'files.list, files.read, files.search, files.create, system.disk, '
             'system.battery, system.network, system.memory, system.update, '
             'system.display, system.audio, weather, vision.describe, '
             'asr.transcribe, tts.speak.')


def load_prompts(path=PROMPTS):
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows


def extract_tool(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if isinstance(obj, dict):
        tc = obj.get("tool_call") or obj
        if isinstance(tc, dict):
            return tc.get("tool") or tc.get("name")
    return None


def score(row, reply):
    reply = reply or ""
    if row["category"] == "tool":
        return extract_tool(reply) == row["expect_tool"]
    low = reply.lower()
    return any(k.lower() in low for k in row.get("expect_any", []))


def mem_available_mb():
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except OSError:
        pass
    return None


def ask(endpoint, model, prompt, timeout=120):
    body = json.dumps({"model": model, "temperature": 0.2, "messages": [
        {"role": "system", "content": "You are Sagarmatha AI. " + TOOL_HINT},
        {"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(endpoint.rstrip("/") + "/v1/chat/completions",
                                 data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    dt = time.time() - t0
    text = data["choices"][0]["message"].get("content") or ""
    toks = (data.get("usage") or {}).get("completion_tokens") or max(1, len(text) // 4)
    return text, dt, toks


def run(rows, endpoint=None, model="sagarmatha", dry=False):
    mem0 = mem_available_mb()
    results = []
    for row in rows:
        if dry:
            reply = (json.dumps({"tool": row["expect_tool"], "args": {}})
                     if row["category"] == "tool" else row["expect_any"][0])
            dt, toks = 0.0, 10
        else:
            reply, dt, toks = ask(endpoint, model, row["prompt"])
        results.append({**row, "reply": reply[:500], "pass": score(row, reply),
                        "seconds": round(dt, 3),
                        "tok_s": round(toks / dt, 2) if dt else None})
    mem1 = mem_available_mb()
    def agg(key):
        out = {}
        for r in results:
            a = out.setdefault(r[key], {"n": 0, "pass": 0})
            a["n"] += 1; a["pass"] += r["pass"]
        for a in out.values():
            a["pct"] = round(100 * a["pass"] / a["n"], 1)
        return out
    speeds = [r["tok_s"] for r in results if r["tok_s"]]
    return {"model": model, "total": len(results),
            "passed": sum(r["pass"] for r in results),
            "pct": round(100 * sum(r["pass"] for r in results) / max(1, len(results)), 1),
            "by_lang": agg("lang"), "by_category": agg("category"),
            "avg_tok_s": round(sum(speeds) / len(speeds), 2) if speeds else None,
            "ram_available_mb_before": mem0, "ram_available_mb_after": mem1,
            "results": results}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--endpoint", default="http://127.0.0.1:8080")
    ap.add_argument("--model", default="sagarmatha")
    ap.add_argument("--prompts", default=str(PROMPTS))
    ap.add_argument("--out", default="model-eval-report.json")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    report = run(load_prompts(a.prompts), a.endpoint, a.model, a.dry_run)
    Path(a.out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{report['passed']}/{report['total']} ({report['pct']}%) "
          f"avg_tok_s={report['avg_tok_s']} -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
