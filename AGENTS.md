# Repository instructions

Use `.agents/skills/rss-to-email-setup/SKILL.md` for onboarding and configuration changes.
Use uv and `make check`. Never test against live email delivery or mutate secrets without explicit authorization.
Keep credentials out of config, logs, fixtures, command arguments and commits.
Default to disabled delivery. After schedule edits run `make sync-schedule`.
