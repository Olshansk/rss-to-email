---
name: rss-to-email-setup
description: Set up or resume this fork's RSS-to-email pipeline using static config, HTML templates, Resend and GitHub Actions. Use when onboarding a fork, changing feeds or delivery schedule, or configuring a Resend secret.
---

# Set up RSS-to-email

1. Read the repository README and applicable AGENTS.md. Check git status and origin; work in the user's fork. Preserve unrelated edits. Use `make setup`.
2. Inspect `feeds.yaml` before editing. Collect recipient, sender and RSS/Atom URLs; offer existing examples, daily at 14:00 UTC, 30 items and `minimal`. Explain that addresses and feed URLs committed in a public fork are public. Use `make onboard` for interactive terminals or make equivalent targeted edits when the user provides values in chat. Preserve custom categories, templates, schedules and existing opt-in. Never turn delivery on during configuration.
3. Run `make sync-schedule` after changing `schedule.frequency` or `schedule.hour_utc`; weekly means Monday, hourly uses minute zero. Show the concrete diff. Reuse the example and templates rather than invent a hosted service.
4. Run `make check` and `make preview`. Preview fetches public feeds but does not send or update state. Inspect the HTML. Do not use real delivery as a test without explicit authorization.
5. Explain Resend setup from README: the user must sign in and create a sending key; `onboarding@resend.dev` only sends to their Resend account email. Other recipients require a verified owned domain. Never promise automatic account/key provisioning. Never request a key in chat, read an existing key, put it in a command argument, or write it to files. After explicit authorization for secret setup, have the user run GitHub's hidden interactive secret prompt in their own terminal against their verified fork. Do not replace secrets silently.
6. Resume by checking config, schedule and secret *names*, never secret values. Report which steps are complete. Keep `delivery_enabled: false` until the user explicitly authorizes activation; commits, pushes, secret changes and workflow dispatch each follow the user's authorization. Do not dispatch a send merely because setup is complete.
7. Explain state recovery and duplicate-delivery limitations in README. Return changed files, verification and remaining activation steps. Do not commit when repository instructions reserve commits to the user.
