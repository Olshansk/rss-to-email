# Set up RSS-to-Email with a coding agent <!-- omit in toc -->

Start with the blogs or topics you like. Your agent can help you find feeds and show you a sample email before you create a Resend account.

[Prompt](#prompt) · [Choose feeds](#choose-feeds) · [Preview the email](#preview-the-email) · [Turn on delivery](#turn-on-delivery)

## Prompt

Copy this into a coding agent that can work with GitHub and run local commands.

```text
Help me fork https://github.com/Olshansk/rss-to-email.
Follow AGENTS_GettingStarted.md in the repo.
Ask what I want to read and how often.
If I don't have feeds yet, suggest a few based on my interests
from https://github.com/Olshansk/rss-feeds.
Show me a preview before I decide whether to turn on delivery.
```

## Choose feeds

If you're the agent, follow [AGENTS.md](AGENTS.md) and the [setup skill](.agents/skills/rss-to-email-setup/SKILL.md) as you work through these steps.

1. **Choose a public fork or a private copy.** Reuse the reader's existing copy if they have one. Before creating a public fork, explain that committed email addresses, feed URLs and reading history are public.
2. **Ask what they read.** Accept RSS or Atom URLs, blog homepages, author names or topics. If they want ideas, suggest up to three active feeds from [Olshansk/rss-feeds](https://github.com/Olshansk/rss-feeds). Show a recent headline from each and let the reader choose.
3. **Confirm the schedule.** Ask whether they prefer a digest or one email per post. Offer a daily digest at **14:00 UTC** by default. Confirm the time in their time zone and explain that the standard schedule uses UTC.

## Preview the email

1. **Check the feed URLs.** Confirm each returns RSS or Atom. Use the direct feed links in [feeds.yaml](feeds.yaml). Replace the sample feeds on a fresh setup unless the reader wants to keep them.
2. **Preview locally.** Keep placeholder addresses and `delivery_enabled: false` for a new setup. Run `make sync-schedule` after schedule changes, then `make check` and `make preview`. Open the freshly generated `preview.html` and show the reader the result.
3. **Review together.** Confirm the selected feeds, delivery mode and schedule. If the reader wants a [Resend usage report](README.md#resend-usage-report), show the sample with `make preview-usage`. It's optional and off by default in forks.

## Turn on delivery

- **Wait for approval.** The first delivery can include older posts. Ask before enabling delivery, changing secrets or triggering a live send.
- **Follow [Send email](README.md#send-email)** in the reader's copy. Have the reader enter their key directly in GitHub Actions secrets. Never ask them to paste it into chat.
- **Confirm what worked.** Distinguish a local preview, a successful workflow run and a message received in the inbox. Explain any remaining steps.
