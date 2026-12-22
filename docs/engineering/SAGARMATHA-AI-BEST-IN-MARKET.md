# Sagarmatha AI — best-in-market audit (2026-12-21)

Honest comparison vs ChatGPT / Claude / Gemini and local assistants.
Sagarmatha AI is local-first: it cannot match frontier cloud model
quality with a 0.5B–1.5B on-device model, and never claims to.
It wins where local matters: privacy, offline, OS integration,
Nepali, no account, no subscription.

| Capability | Cloud assistants | Sagarmatha AI now |
|---|---|---|
| Chat + history + markdown | yes | yes (GUI, sqlite) |
| Local file RAG + citations | upload-based | yes, offline BM25, `[n] path:lines` |
| Web search + sources | yes | opt-in `--online` only, cited |
| Vision | yes | metadata + OCR only — no vision model pinned yet |
| Code runner | sandbox | Python, rlimits/timeout, `--yes`; same-user, not hostile-code boundary |
| Artifacts | yes | save/list md/html/code locally |
| Prompt library | partial | built-in EN/Nepali + user prompts |
| Memory profile | yes | local profile injected into prompts |
| Plugins/tools | store | local manifests, safe tool ids only, no arbitrary code |
| Voice Nepali | partial | Piper ne TTS + whisper ne STT pinned, opt-in mic |
| OS control | no | safe typed tools, diagnose, profiles |
| Offline / privacy | no | yes, web off by default |
| Model quality | frontier | small local Sagarmatha model — honest limit |

## Commands
`sagarmatha-ai rag index|search|stats|clear`, `web [--online] <q>`,
`vision <img>`, `run --yes <python>`, `artifact save|list`,
`prompt list|add|use`, `profile [key value]`, `plugin [enable|disable]`,
`plus` (status). Chat automatically uses profile + RAG citations.

## Unproven / next
- Real GTK GUI buttons for Plus features (CLI + core done).
- Vision model, embeddings RAG, llama/whisper/piper binaries in ISO.
- Live web search quality depends on network + DDG availability.
