# Phase 1 status (2026-12-21, local only, unproven in ISO)
Implemented: bishal-ai CLI (hardware/route/models/download/ask),
router 60%-RAM cap (skips unpinned tiers), licence-accept gate,
storage cap, checksum-verify-or-delete download.
Engine pin: llama.cpp v1.2.0 (latest official release checked
2026-12-21), source tarball SHA-256
37b7738ab4410424bc0534720c39b9cfd0157f2ee99f971b2428f512c386f895
(downloaded from github.com/ggml-org/llama.cpp and hashed locally).
scripts/build-llama.sh verifies that hash before building
llama-server (CPU, GGML_NATIVE=OFF for portability).
.github/workflows/build-llama.yml is a LOCAL DRAFT: the connector
cannot push workflow files; apply via GitHub web UI, then dispatch.
Model catalogue (pinned, Apache-2.0, official upstream repos,
lfs sha256 cross-checked with X-Linked-ETag 2026-12-21):
Sagarmatha Lite Q4_K_M 491,400,032 B sha256 74a4da8c...;
Sagarmatha Standard Q4_K_M 1,117,320,736 B sha256 6a1a2eb6...
Large tier unpinned on purpose (3B sibling is non-commercial licence,
7B GGUF split-file); manager refuses it.
Service: sysusers.d creates unprivileged bishal-ai user,
tmpfiles.d state dirs, branding hook runs both; unit only starts
when /usr/local/bin/llama-server AND a model exist
(ConditionPathExists), 127.0.0.1 only, MemoryMax 60%.
Unproven: llama.cpp not built yet (workflow draft unapplied),
no model downloaded, no inference/benchmark, not in any ISO.
No fake answers: ask errors honestly until server runs.
