---
name: rss-to-email-setup
description: Set up, preview, or resume an RSS-to-email fork running on GitHub Actions and Resend. Use to configure feed URLs, digest mode, templates, schedule, or delivery.
---

# Set up RSS-to-email

## Start with a preview

1. Read the repository's README and applicable `AGENTS.md`. Check Git status and identify the fork before editing; preserve unrelated work.
2. Inspect `feeds.yaml` (or use `feeds.example.yaml` if missing). Ask for the feed URLs if the user didn't supply them. Offer the defaults if useful: daily at 14:00 UTC, 30 items, `minimal` template, and a batched digest. Set `digest.mode: per_entry` only if they want one email per post. The minimal template also supports `show_legend`, `show_publish_time` (UTC), and `card_gap_px`; use the README defaults unless the user requests changes.
3. Use `make onboard` in an interactive terminal or make equivalent targeted config edits. Preserve existing categories, templates, and schedules unless the user wants them changed. Leave `delivery_enabled: false` for a new setup. If the fork already sends mail, don't toggle delivery without the owner's approval. Address placeholders are fine for preview. Explain that addresses, feeds, and committed seen-post URLs are visible in public forks.
4. Run `make sync-schedule` if changing frequency or hour. Check the resulting config and workflow diff. Run `make check` and `make preview`; inspect `preview.html` before reporting success. Preview fetches the configured feeds but does not send or write state. If there are no new items, verify whether a new preview was actually written rather than claiming a stale file as output.

## Offer delivery separately

- For a one-email test, use the README's isolated smoke workflow only with explicit permission to send. The sandbox address can deliver only to the Resend account email. The smoke workflow uses `RESEND_TEST_API_KEY` and leaves scheduled delivery and seen state alone.
- For regular delivery, the owner verifies a domain, sets the desired sender and recipient, and saves `RESEND_API_KEY` in the intended fork's Actions secrets. Have the owner enter the key through the GitHub settings UI or `gh secret set`'s interactive prompt. Never ask for a secret in chat, inspect a secret value, pass it as a command argument, or write it to a tracked file. Verify secret names only.
- Ask before enabling delivery or dispatching a live workflow. Explain that the first live run may send older unseen items, that state belongs to the fork (not the recipient), and that ambiguous provider acceptance should be checked before retrying. Follow the owner's authorization for commits, pushes, secret changes, and workflow dispatch.
- Close with the config and schedule used, the preview or checks you actually verified, and what remains for live delivery. Distinguish local rendering from inbox verification.
