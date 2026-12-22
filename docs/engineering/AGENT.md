# Sagarmatha agent (2026-12-22)

Goal: an agent that does real work offline on weak hardware. Honest
framing: a 1.5B/4B local model with tools is useful, not
super-intelligent. It can pick wrong tools/facts; the runtime —
not the model — owns safety, step caps and evidence.

## Research conclusions
- Sagarmatha Pro: native `<tool_call>` format, BFCL-v3 61.9,
  Apache-2.0, non-thinking (fast). llama-server needs `--jinja` so
  tool calls parse into structured `tool_calls`.
- Sagarmatha Standard (4 GB tier) also emits native tool calls via the same
  template (verified live 2026-12-22), but reasoning is weaker.
- ReAct loop with hard caps (3-7 steps QA agents), one action per
  step, observation fed back, repeat-action stop, deadline.
- Reflection only on tool errors (fix args / switch tool), max
  steps total — unbounded reflection loops burn CPU on weak PCs.
- Speed: Q4_K_M weights, q8_0 KV cache (halves KV), flash-attn,
  `--parallel 1`, `cache_prompt` KV-prefix reuse across steps,
  ctx sized to tier (2048/4096), threads = cores-1.
- Speculative decoding: only >=12 GB RAM with same-family draft.
  On 8 GB the draft's ~0.5 GB is better spent on the main model;
  CPU speculation gains are inconsistent in published tests.

## Architecture (`sagarmatha_agent.py`)
1. Hybrid planner: deterministic intents + arithmetic become plan
   steps with zero LLM calls. Numbers always come from tools —
   real 1.5B test hallucinated disk size and 123*45=5635 when
   left to prose; hybrid plan returns tool evidence instead.
2. LLM loop: native tool_calls (fallback `<tool_call>` JSON parse),
   one tool/step, observation truncated to 1500 chars, reflection
   on error, repeat stop, step cap by tier (3/4/6, hard cap 10),
   300 s deadline.
3. Tools: existing registry (15) + files.list/read/search,
   calc.eval (AST whitelist, no eval), knowledge.search (FTS),
   memory.recall, shell.readonly (allowlist, no shell=True),
   web.search + artifact.save (low-risk, confirmation required).
   High-risk privileged tools are not even offered to the model.
4. Memory/RAG: sqlite memory + FTS knowledge + Plus profile/RAG
   context injected into the agent system prompt.
5. Every step audited (`agent_run`, `agent_tool_run`), shown in
   GUI ("Agent steps:") and CLI stderr. GUI Agent toggle default
   on; CLI `sagarmatha-ai agent [--yes] <goal>` / `agent status`.

## Tiers
| RAM | Model | ctx | steps |
|---|---|---|---|
| <3 GB | Sagarmatha Lite Q4_K_M | 2048 | 3 |
| 4 GB | Sagarmatha Standard Q4_K_M | 2048 | 4 |
| 8 GB | Sagarmatha Pro Q4_K_M | 4096 | 6 |

## Verified 2026-12-22
- Mock-LLM tests 8/8: tiers, safe tools, fast path, loop,
  reflection+repeat stop, text tool-call fallback, step cap,
  confirm gate.
- Real Sagarmatha Standard via llama-server --jinja: native tool call
  emitted (disk.usage); multi-part goal then fixed by hybrid
  planner (disk + calc both tool-sourced, 5535 correct, ~0 s).
- files.search attempt failed on `/home` path; home aliases now
  normalized. Full agent quality on 4B unproven (RAM), ISO/gate
  proof pending.
