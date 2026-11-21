# Fork setup plan <!-- omit in toc -->

## Table of Contents <!-- omit in toc -->
- [Implementation](#implementation)
- [Verification](#verification)

## Implementation
1. Add a resumable CLI that collects recipient, sender and feeds, preserves existing configuration, and synchronizes an opinionated UTC schedule.
2. Keep delivery disabled until explicitly enabled in static config; add HTML dry-run preview without credentials or state writes.
3. Provide a portable repo-local agent skill and safe interactive GitHub secret instructions; no account provisioning or live sends.
4. Serialize workflow sends, restrict sending to the default branch, tolerate absent state, and preserve state after failures with a recovery artifact.
5. Document delivery ambiguity and provider idempotency boundaries rather than claim exactly-once delivery.

## Verification
Run make check, offline fixture integration tests for preview/send failure/state, setup resume/schedule tests, and inspect the workflow. Leave all changes uncommitted; no live external mutations.

## Results
- Implemented local onboarding, explicit delivery opt-in, fixture-tested previews, schedule synchronization, repo skill, and workflow state recovery.
- `make check` attempted but machine Xcode license blocks `/usr/bin/make` before target execution. Ran its exact constituent checks directly: Ruff lint and format passed, schedule check passed, 23 pytest tests passed.
- Repo-local skill passed `quick_validate.py`; `git diff --check` passed.
- No live sends, credentials, secret changes, commits, pushes or deployments. Changes remain on `feat/fork-setup`.
- Deliberately retain a documented at-least-once/ambiguous-delivery boundary instead of implementing a persistent provider outbox. See README recovery instructions before retrying ambiguous sends.

## Follow-up verification

- Resuming with blank answers now preserves the original file. Editing feed URLs keeps categories and metadata for retained URLs; new feeds use the default category.
- Added a subprocess test with one loopback RSS feed and a fake Resend client. It checks dry-run HTML/no state, exactly one mock delivery, persisted seen IDs, and suppression of a second delivery.
- Keep live delivery and the existing schedule unchanged. This test requires no credential or GitHub dispatch; a real inbox smoke test is separate.
