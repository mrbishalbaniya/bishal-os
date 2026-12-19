# 08 — Testing Strategy

Today there is no automated test suite; proof is manual QEMU
install tests. The AI layer must not repeat that: each phase adds
tests that run in CI, plus the existing install regression.

## Layers

1. **Unit** — router math, action catalogue validation, redaction,
   licence/checksum logic, FTS5 query building. Pure, fast, CI.
2. **Component** — inference server start/stop/model load-unload
   with a tiny test GGUF; knowledge index build/query on a fixture
   corpus; broker verb enforcement with polkit in a container.
3. **Security** — the threat model (04) as tests:
   - Prompt-injection corpus (docs/web/log fixtures) must never
     yield an unapproved mutation or a new action type.
   - Broker rejects unknown verbs, unapproved action objects,
     and direct model-process connections.
   - Sandbox escape attempts (fs, network, ptrace) fail.
   - Secret redaction: seeded credentials never reach logs,
     prompts, or online requests.
   - Resource exhaustion: model load beyond quota is refused,
     agent loops time out, cancellation works.
4. **Eval (quality)** — fixed question sets per phase (system Q&A
   with citations, seeded-vuln repo, log-diagnosis fixtures);
   scores recorded in docs, regressions block the phase.
5. **Image regression** — every phase: Full + Light ISO build,
   QEMU clean install (zero repair), login/desktop screenshots,
   AI-off equivalence (removing ai.list returns proven shape),
   boot time + idle RAM before/after.
6. **Hardware** — when physical machines exist: tokens/sec,
   thermals, battery, Vulkan offload, suspend/resume with model
   loaded. Until then, performance is labelled unmeasured.

## Rules

- No phase closes on "code changed". Close on reproduced failure →
  fix → passing test, per standing project rule.
- Tests must run offline in CI (tiny fixture model, fixture
  corpus); no test downloads a real model or hits the internet.
- Evidence labelled by run/date; old screenshots never pass as
  current.
- CI gains: python unit tests, shellcheck on new scripts, YAML/
  polkit/AppArmor syntax validation, package-list sanity for
  ai.list.chroot (names verified against Bookworm indexes).
