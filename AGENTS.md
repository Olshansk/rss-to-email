# Repository instructions

For first-time setup, start with [AGENTS_GettingStarted.md](AGENTS_GettingStarted.md).
Use the [rss-to-email-setup skill](.agents/skills/rss-to-email-setup/SKILL.md) for onboarding and configuration changes.
Use uv and `make check`. Never test against live email delivery or mutate secrets without explicit authorization.
Keep credentials out of config, logs, fixtures, command arguments and commits.
Default to disabled delivery. After schedule edits run `make sync-schedule`.

Register personal sources in src/rss_to_email/feeds. Source defaults to pass-through.
Filter archives before selection and transform only selected items. Keep IDs and order stable.
Preserve the legacy *-trial.json paths, Resend key prefixes, concurrency group and
RSS_SIMON_TRIAL_START variable across renames. Test with make preview-feed FEED=hacker-news.
