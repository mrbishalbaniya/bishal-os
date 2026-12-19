# Phase 1 status (local only, unproven)
Implemented: bishal-ai CLI (hardware/route/models/download/ask),
router 60%-RAM cap, model manager refusing unpinned URL/SHA-256,
licence-accept gate, storage cap, systemd unit (unprivileged
bishal-ai user, 127.0.0.1 only, MemoryMax 60%).
CI design: separate manual workflow in debian:bookworm container,
build llama.cpp from pinned release tag + recorded source SHA-256
(fill both at apply time from upstream release, never guess),
cmake CPU build, install llama-server to /usr/local/bin in image,
upload binary artifact; do NOT bundle model weights.
Unproven: no llama.cpp build run, no model downloaded, no
benchmark, not in any ISO, service user creation hook pending.
