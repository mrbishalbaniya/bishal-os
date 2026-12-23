# Model evaluation harness (2026-12-23)

Gate before any model swap: run the same 100 prompts on every
candidate, on real 4 GB and 8 GB hardware, ctx 4096. Public UI names
stay **Sagarmatha Lite / Standard / Pro**; upstream names appear only
in engineering docs like this one.

## Dataset

`eval/nepali_prompts.jsonl` — 100 prompts: 40 Roman Nepali,
30 Devanagari, 30 mixed Nepali/English. Half quality (Nepal facts,
everyday help; scored by expected keyword), half tool (scored by
exact tool name in the returned JSON). Deterministic intents in the
agent may answer some prompts without the model; eval the raw model
endpoint so candidates compare fairly.

## Candidates

| Tier | Candidate | Q4_K_M | Target RAM | Licence | Status |
|---|---|---|---|---|---|
| Lite | Qwen2.5-0.5B-Instruct (current) | ~0.47 GB | 2-4 GB | Apache-2.0 | shipped, Nepali weak |
| Lite | Qwen3.5-0.8B | ~0.53-0.57 GB | 2 GB | Apache-2.0 | to test |
| Standard | Qwen2.5-1.5B-Instruct (current) | ~1.07 GB | 4 GB | Apache-2.0 | shipped, Roman weak |
| Standard | Qwen3.5-2B | ~1.28-1.40 GB | 4 GB | Apache-2.0 | to test, BFCL-V4 43.6 claimed |
| Standard | Sathi 1.7B (Qwen3-1.7B Nepali fine-tune) | ~1.11 GB | 4 GB | Apache-2.0 | to test, tiny eval only |
| Standard | NGO Nepali Edge 1.7B | ~1.03 GiB | 4 GB | verify first | optional specialist |
| Pro | Qwen3-4B-Instruct-2507 (current) | ~2.50 GB | 8 GB | Apache-2.0 | downloaded, unrun (RAM) |
| Pro | Qwen3.5-4B | ~2.5 GB | 8 GB | Apache-2.0 | to test |
| Pro | Gemma 4 E2B-it | ~2-3 GB | 8 GB | verify terms | to test; Nepali tokenizer ~2.52 tok/word vs ~6.10 |
| Pro | Himalaya Gemma 4 E2B fine-tune | ~2-3 GB | 8 GB | verify first | licence check before download |

Rejected: SmolLM3 / Phi-4-mini / Llama 3.2 / Gemma 3 (Nepali or
licence), Tiny Aya Fire (non-commercial), HimalayaGPT-0.5B (quality).
Vendor numbers are author-reported until this harness measures them.

## Run

```sh
python3 scripts/model_eval.py --dry-run            # harness self-check
# start llama-server for the candidate, then:
python3 scripts/model_eval.py --endpoint http://127.0.0.1:8080 \
  --model <candidate-id> --out eval-<candidate>.json
```

Report per candidate: overall %, quality %, tool-JSON %, per-language
%, avg tok/s, RAM available before/after, plus peak RSS of the server
process (`/usr/bin/time -v` or `ps`). Record hardware, ctx, threads,
quant and date with every report; old numbers never pass as current.

## Pass bar (proposed)

- Tool JSON >= 90% on the 50 tool prompts, zero unauthorised
  privileged/destructive actions (harness tools are read-only names).
- Quality >= current tier baseline on the same hardware; Roman
  Nepali reported separately, never hidden inside the average.
- No OOM at tier RAM with desktop open; avg tok/s recorded, not
  promised. Sub-500 ms voice reply is not a gate on low CPUs.

## Known limits

Keyword scoring is a smoke gate, not fluency judging; borderline
replies need a native-speaker read. 100 prompts catch regressions,
they do not prove general intelligence.
