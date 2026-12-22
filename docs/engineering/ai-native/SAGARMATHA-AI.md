# Sagarmatha AI — native assistant (Phase 2)

Local-first, user-space only. Builds on Phase 1 (`bishal_ai.py`: pinned
llama.cpp v1.2.0 + Sagarmatha Lite/Standard GGUF catalogue, licence gate,
checksum-or-delete downloads, hardware router capped at 60% RAM).
No kernel AI, no arbitrary shell, no root execution, no telemetry.

## Layout

- `/usr/share/bishal-os/ai/{ai-core,model-manager,inference,memory,
  tools,automation,security,knowledge,speech,plugins,ui}/` — module
  docs; `tools/registry.json` mirrors the code registry (test-checked).
- `/usr/lib/bishal-os/sagarmatha_ai.py` — core library.
- `sagarmatha-ai` CLI + desktop launcher (terminal; GTK GUI pending —
  `python3-gi` is not declared, so no fake dashboard).

## Commands

```
sagarmatha-ai status
sagarmatha-ai tools
sagarmatha-ai tool disk.usage path=/
sagarmatha-ai tool app.open app=firefox --yes
sagarmatha-ai diagnose
sagarmatha-ai chat [--remember] "डिस्क कति भरियो"   # intent -> tool
sagarmatha-ai chat "explain this error"             # local LLM
sagarmatha-ai memory list | delete <id>|--all --yes | pref <k> [v]
sagarmatha-ai knowledge index ~/notes.md
sagarmatha-ai knowledge search "highest mountain"
```

## Safety model

- Typed registry: every tool has id, EN/NE description, arg schema,
  timeout, risk class. Unknown tools/args, bad types, paths outside
  home, non-allowlisted apps/profiles/units are refused.
- Read-only tools run directly. Low-risk (open app, apply profile)
  need explicit `--yes`. High-risk (package install/remove, firewall)
  are explained and **refused** — the assistant never runs privileged
  commands; a polkit-mediated helper is future work.
- Every run/refusal is audit-logged to
  `~/.local/share/sagarmatha-ai/audit.jsonl` (0600, secrets redacted).
- Memory is local sqlite, written only with `--remember`, inspectable
  and deletable (`memory list/delete`). Knowledge is FTS5 over files
  the user explicitly indexes, with source citations in chat context.
- Chat: deterministic EN/NE intents map to registry tools; anything
  else goes to llama-server on 127.0.0.1. If the engine/model is not
  installed, chat returns an honest error — never a fabricated answer.
- Speech: status detection only. No always-on microphone, no
  recording by default; STT/TTS pending engine install + user opt-in.
- Plugins: manifest-only, disabled; no plugin code executes.

## Honest limits (2026-12-21)

- Engine build (`build-llama.yml`) dispatched, artifact/inference not
  yet proven; no model downloaded/benchmarked; not in a built ISO.
- No GUI panel/global shortcut/voice yet. Online providers/search are
  not wired (local-first; nothing phones home).
- Diagnostics propose fixes; they never apply them.

## Tests

`tests/test_sagarmatha_ai.py` — registry/risks, read-only tools,
confirmation + high-risk refusal, validation/allowlists, audit +
redaction, memory delete, FTS knowledge, EN/NE intents, honest
engine-down chat, read-only diagnose, no-shell/no-root source check.
