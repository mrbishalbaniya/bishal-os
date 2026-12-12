# Bishal OS — Daily Maintenance

Date: 2026-12-13.

## Honest status: NOT RUNNING

No daily maintenance automation exists yet. Nothing runs in the
background on a schedule, and this document does not pretend
otherwise. It is the design to implement in Phase 5, triggered by a
real scheduler (GitHub Actions cron or an explicit manual run).

## Designed workflow (when scheduled)

1. Check repo changes since last run; run CI checks.
2. Check Debian security advisories for Bookworm packages in our
   lists; list affected packages, do not auto-upgrade blindly.
3. Check for kernel/package updates; review release notes for
   breaking changes before proposing.
4. Review BUG_TRACKER.md; re-test fixed-unverified items when a new
   ISO exists.
5. Run smoke test on the latest ISO artifact if present.
6. Check ISO size / package-list drift between editions.
7. Produce a short dated report (changes, advisories, test results,
   proposed fixes) as a GitHub issue or committed report file.
8. Only safe, verified fixes are applied automatically; anything
   high-risk waits for Bishal's approval.

## Implementation notes

- GitHub Actions `schedule:` cron (weekly is probably enough for a
  personal distro; daily only if advisories justify it).
- Workflow file changes cannot be pushed by the Muse GitHub App
  (no workflows permission); they go through the GitHub web UI.
- Never install unstable/newer packages just for freshness; Bookworm
  stability is the point.
