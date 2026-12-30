# RSS-to-Email <!-- omit in toc -->

Get new posts from the RSS and Atom feeds you follow in your inbox. Choose a digest or one email per post.

> [!TIP]
> **Setting up with a coding agent?** Copy this prompt into your agent. You can start with a topic or a favorite blog.
>
> ```text
> Help me fork https://github.com/Olshansk/rss-to-email.
> Follow AGENTS_GettingStarted.md in the repo.
> Ask what I want to read and how often.
> If I don't have feeds yet, suggest a few based on my interests
> from https://github.com/Olshansk/rss-feeds.
> Show me a preview before I decide whether to turn on delivery.
> ```
>
> [Read the setup guide](AGENTS_GettingStarted.md) · [Browse available feeds](https://github.com/Olshansk/rss-feeds)

GitHub Actions checks your feeds on a schedule, [Resend](https://resend.com/) delivers the email, and your repo tracks the posts it already sent.

| Blogtrottr free email with an ad | Same post in RSS-to-Email |
| --- | --- |
| ![Blogtrottr email with an ad above the Datasette Lite post](docs/images/blogtrottr.png) | ![RSS-to-Email preview of the same Datasette Lite post](docs/images/simon-preview.png) |

Both screenshots show the same [post from Simon Willison’s feed](https://simonwillison.net/2026/Dec/4/datasette-lite/). The Blogtrottr crop shows the ad above the post.

<details>
<summary>One daily HN email using RSS</summary>

![Hacker News digest with a linked list of 30 posts and the first two story cards](docs/images/hacker-news-digest.png)

A preview of a delivered digest from the [Hacker News RSS feed](https://news.ycombinator.com/rss), rendered without inbox details.

</details>

[Try it](#try-it) · [Send email](#send-email) · [Resend usage report](#resend-usage-report) · [Pricing](#pricing) · [Reference](#reference)

## Try it

With [uv](https://docs.astral.sh/uv/getting-started/installation/) and Make installed:

```bash
git clone https://github.com/Olshansk/rss-to-email.git
```

```bash
cd rss-to-email
```

```bash
make preview
```

Open `preview.html` in your browser. The preview renders the included feeds locally without an account or API key. Run `make onboard` to paste your own RSS or Atom URLs, keep the example email addresses, then run `make preview` again.

<details>
<summary>See the onboarding prompts</summary>

![The make onboard prompts with example addresses and delivery disabled](docs/images/onboarding.png)

</details>

## Send email

1. Fork this repo for public settings, or push a copy to a new private repo to keep your inbox address, feed URLs, and reading history private.
2. Run `make onboard` in your copy. Set the destination inbox and a sender on a domain you’ve [verified in Resend](https://resend.com/domains).
3. Create a [Resend sending key](https://resend.com/api-keys) and save it as the `RESEND_API_KEY` Actions secret in your copy.
4. Set `delivery_enabled: true` in `feeds.yaml`. If you change the schedule, run `make sync-schedule`. Commit the config and any workflow change to your default branch.
5. Enable Actions in your copy if prompted, then run **Send RSS Digest** once from the Actions tab or wait for the schedule.

The first run can send older posts still in the feeds. It sends up to `digest.max_items` posts, and the workflow needs permission to push its state to the default branch.

<details>
<summary>Timing and email layout</summary>

The default schedule is daily at 14:00 UTC. Use `schedule.frequency` for `hourly`, `daily`, or `weekly` (Monday), and `schedule.hour_utc` for the daily or weekly hour. GitHub can delay scheduled runs.

In [`feeds.yaml`](feeds.yaml), use `digest.mode: digest` for one message per batch or `digest.mode: per_entry` for one message per post. This choice applies to all feeds in the file. In per-entry mode, `max_items` caps emails per run and the preview shows the first email.

With one new post, a digest still goes out on schedule. With no new posts, neither mode sends an email. Poll often enough that posts stay in the feed between runs. A post that disappears before the next check can be missed, and edits to a previously sent ID won't trigger another email.

The [personal digest workflow](.github/workflows/simon-sandbox.yml) runs only in the original repository. It skips empty batches and tracks its own history in `state/*-trial.json`. Forks can ignore those files. To follow any of these feeds in your copy, add its URL to `feeds.yaml`.

| Pacific time | Digest |
| --- | --- |
| 6 AM | [Simon Willison](https://simonwillison.net/atom/everything/) |
| 4 PM | [OpenAI News and Developer Blog](https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_openai_main.xml) |
| 4 PM | [Vitalik Buterin](https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_vitalik.xml) in a separate email |
| 6 PM | Simon Willison |
| 6 PM | [Hacker News](https://news.ycombinator.com/rss) in a separate email |

Choose `minimal`, `hackernews`, or `dark` for `digest.template`. Add your own Jinja template to [`templates/`](templates/) and use its filename without `.html`. The default template keeps links, lists, quotes, and code from feed HTML. Use the `feed_summary` filter in custom templates to sanitize feed excerpts.

</details>

## Resend usage report

> [!TIP]
> **Using a coding agent?** Start with the [setup prompt](AGENTS_GettingStarted.md#prompt), then ask it to preview the optional Resend report and help you choose a schedule.

Get a separate email every Monday at 9 AM Pacific, even when no feeds have new posts.
It shows how much of each daily and monthly allowance you've used, how much remains, and when each resets.
Resend counts sent and received email across the account. The snapshot is taken just before the report itself goes out.

![Sample report showing 18 of 100 daily emails and 1,260 of 3,000 monthly emails used](docs/images/resend-usage.png)

The screenshot uses sample data. Run `make preview-usage` to render `usage-preview.html` offline.

### Enable it in a fork <!-- omit in toc -->

1. [Set up delivery](#send-email). The report uses the same sender and recipient.
2. Resend's [Usage API](https://resend.com/changelog/account-usage-api) requires a full-access key. If your sending key is restricted, store a separate full-access key for the same account as the `RESEND_USAGE_API_KEY` Actions secret. Only the [report workflow](.github/workflows/resend-usage.yml) uses this secret.
3. Set the Actions variable `RESEND_USAGE_REPORT` to `true`. Forks default to off. The original repository uses its existing personal digest inbox. Set the variable to `false` to stop reports in either case.

### Change the schedule <!-- omit in toc -->

Edit this block in [feeds.yaml](feeds.yaml), run `make sync-schedule`, and commit the config and workflow together.

```yaml
usage_report:
  frequency: weekly
  weekday: 1
  hour_pacific: 9
```

Choose `daily`, `weekly` (0 for Sunday through 6 for Saturday), or `monthly` (the first of the month). The hour uses a 24-hour clock and follows Pacific daylight saving time.

Changes to the report code or workflow on `main` trigger a read-only access check. It sends no email and logs no counts.
If Resend denies access during a scheduled run, you'll get a permissions notice when sending is still available.
If you've exhausted your sending quota, check the workflow run in Actions.

## Pricing

USD as of December 5, 2026, except where noted.

| Service | Cost | What it covers |
| --- | --- | --- |
| RSS-to-Email | Free (MIT) | Local preview and the software. Automated delivery uses GitHub Actions and Resend. |
| Blogtrottr | Free with ads. No Ads is $10.59 / 6 months or $18.99 / year. | Hosted RSS-to-email with unlimited subscriptions on these tiers. [Plans and pricing](https://blogtrottr.com/pricing/?cur=usd) |
| Buttondown | Basic was $9 / month in a December 28, 2026 upgrade offer for up to 1,000 subscribers. | Hosted newsletter RSS-to-email automation. [Pricing](https://buttondown.com/pricing) · [RSS-to-email documentation](https://docs.buttondown.com/rss-to-email) |
| Resend | Free for 3,000 emails / month and 100 / day. Pro is $20 / month for 50,000. | Email delivery. Regular sending uses a verified domain, which may cost extra if you need to buy one. [Transactional pricing](https://resend.com/pricing?product=transactional) |
| GitHub Actions | Free on standard runners in public repos. Private repos draw from the account’s included usage. | Scheduled runs. Private usage beyond the included allowance can incur charges. [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) |

### Why bring your own email account?

Hosted RSS-to-email services have to fund delivery and their own infrastructure. For example, Buttondown's December 28, 2026 upgrade offer bundled RSS-to-email into monthly plans at $9 (1,000 subscribers), $29 (5,000), $79 (10,000), and $139 (20,000). These are a dated offer, not a guarantee of current pricing. Its public pricing page also lists RSS-to-email as a $9/month add-on.

RSS-to-Email takes a different approach: the software is free, and readers use their own Resend account and sending key. Each reader controls their own quota, billing and domain; there is no shared sending allowance or subscription fee charged by this project. Light personal usage can fit within the provider's free tier. Higher volume, a purchased sending domain or private GitHub Actions usage may cost extra. This keeps the cost of sending with the person who actually sends the email, rather than bundling it into the software.

## Reference

<details>
<summary>Deduplication and delivery recovery</summary>

Actions saves seen item IDs in `state/feed-cache.json` after Resend accepts each email. State belongs to the Git repository, so changing the recipient keeps the same history. A fork inherits any committed state. Keep a private copy if your settings or post URLs are sensitive.

If sending succeeds but the state push fails, restore `state/feed-cache.json` from the run’s `digest-state` artifact before retrying. After an ambiguous provider error, check Resend activity before rerunning. A retry can send duplicates if the provider accepted the email and the workflow failed before saving state.

</details>

<details>
<summary>Development and agent-assisted setup</summary>

Run `make check` for lint, format, schedule, and test checks. The integration tests use a loopback feed and fake sender to verify preview, state persistence, and deduplication.

Coding agents can follow the [repo-local setup guide](.agents/skills/rss-to-email-setup/SKILL.md).

</details>

[MIT License](LICENSE)
