# RSS-to-Email <!-- omit in toc -->

Own your information pipeline.

This is forkable RSS-to-email automation for people who want transparent, programmable digests without a hosted feed reader.

You bring GitHub Actions, a Resend account, and your inbox.
This repo provides the orchestration, formatting, state, and defaults.

## Table of Contents <!-- omit in toc -->

- [Quick Start](#quick-start)
- [Step 1: Fork This Repo](#step-1-fork-this-repo)
- [Step 2: Get a Resend API Key](#step-2-get-a-resend-api-key)
- [Step 3: Add Your Feeds](#step-3-add-your-feeds)
- [Step 4: Add Your Secret to GitHub](#step-4-add-your-secret-to-github)
- [Step 5: Run the Digest](#step-5-run-the-digest)
- [Showcase Your RSS Feeds](#showcase-your-rss-feeds)
- [Customize the HTML](#customize-the-html)
- [State](#state)
- [Local Development](#local-development)
- [Guided setup and activation](#guided-setup-and-activation)
- [Manual one-inbox smoke test](#manual-one-inbox-smoke-test)
- [One email per entry](#one-email-per-entry)
- [Delivery recovery](#delivery-recovery)

## Quick Start

Fork the repo and follow [Guided setup and activation](#guided-setup-and-activation). Delivery starts disabled.

```bash
git clone https://github.com/YOUR_USERNAME/rss-to-email.git
cd rss-to-email
```

```bash
make setup
```

```bash
make test
```

## Step 1: Fork This Repo

1. Click **Fork** on GitHub.
2. Keep the fork public or private.
3. Clone your fork locally if you want to edit files from your machine.

The repo can be public.
Your API key must stay private in GitHub Secrets.

## Step 2: Get a Resend API Key

1. Go to [Resend API Keys](https://resend.com/api-keys).
2. Create an API key.
3. Copy it once.
4. Verify the sending domain or sender you plan to use in [Resend Domains](https://resend.com/domains).

Do not paste the Resend key into `feeds.yaml`, `.github/workflows/digest.yml`, `README.md`, commits, issues, or pull requests.

## Step 3: Add Your Feeds

Edit `feeds.yaml`.

```yaml
feeds:
  - url: https://news.ycombinator.com/rss
    category: tech
  - url: https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_paulgraham.xml
    category: essays

email:
  to: you@example.com
  from: rss@yourdomain.com
  subject: RSS Digest

schedule:
  frequency: daily

digest:
  mode: digest
  max_items: 30
  template: minimal
```

Use `email.to` for the inbox receiving the digest.
Use `email.from` for the verified Resend sender.
Single-feed emails use the feed name and either the article title or post count as their subject and heading. Use `email.subject` as the label for mixed-feed digests.

## Step 4: Add Your Secret to GitHub

Add the Resend key as a repository secret.

GitHub path:

```text
Repo → Settings → Secrets and variables → Actions → New repository secret
```

Use this exact name:

```text
RESEND_API_KEY
```

Paste the Resend API key as the secret value.

Keep secrets private:

| Status | Rule |
|---|---|
| ✅ | Store `RESEND_API_KEY` only in GitHub Actions secrets |
| ✅ | Keep your repo public if you want |
| ❌ | Do not commit API keys |
| ❌ | Do not put secrets in `feeds.yaml` |
| ❌ | Do not paste secrets into workflow YAML |

GitHub docs: [Using secrets in GitHub Actions](https://docs.github.com/en/actions/security-guides/using-secrets-in-github-actions)

## Step 5: Run the Digest

Go to:

```text
Repo → Actions → Send RSS Digest → Run workflow
```

The workflow:

1. Installs dependencies with `uv` and checks the synchronized schedule.
2. Fetches your RSS feeds.
3. Sends one digest email through Resend only when `delivery_enabled: true` and new items exist.
4. Commits `state/feed-cache.json` so old items do not resend.

The default schedule is in `.github/workflows/digest.yml`.

```yaml
on:
  schedule:
    - cron: "0 14 * * *"
```

GitHub cron uses UTC.
Edit the schedule in `feeds.yaml` and run `make sync-schedule` when you want a different delivery time.

## Showcase Your RSS Feeds

You can mix official feeds, generated feeds, and personal feeds.

Official RSS:

```yaml
feeds:
  - url: https://news.ycombinator.com/rss
    category: tech
  - url: https://hamel.dev/index.xml
    category: essays
```

Generated feeds from [`rss-feeds`](https://github.com/Olshansk/rss-feeds):

```yaml
feeds:
  - url: https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_news.xml
    category: ai
  - url: https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_paulgraham.xml
    category: essays
```

Your own feed:

```yaml
feeds:
  - url: https://yourdomain.com/rss.xml
    category: personal
```

## Customize the HTML

Digest templates with excerpts render basic formatting from HTML feeds (links, lists, quotes, and code).
The `feed_summary` filter sanitizes feed HTML and strips images, embeds, and publisher styles. Plain-text
excerpts stay escaped. Use the filter, rather than marking a raw feed field safe, in custom templates.

Templates live in `templates/` and use Jinja2.

Available templates:

| Template | Use |
|---|---|
| `minimal` | Clean default digest |
| `hackernews` | Compact link-heavy digest |
| `dark` | Dark email layout |

Choose a template in `feeds.yaml`.

```yaml
digest:
  template: hackernews
```

To make your own template:

1. Copy `templates/minimal.html`.
2. Rename it, for example `templates/my-template.html`.
3. Edit the HTML.
4. Set `digest.template` to the filename without `.html`.

```yaml
digest:
  template: my-template
```

Template variables:

| Variable | Meaning |
|---|---|
| `generated_at` | UTC render time |
| `feeds` | Feed titles included in the digest |
| `items` | New items selected for this digest |
| `items_by_category` | Items grouped by `category` |

Each `item` has:

| Field | Meaning |
|---|---|
| `item.title` | Item title |
| `item.url` | Item link |
| `item.summary` | Feed summary or description |
| `item.published_display` | Date formatted as `YYYY-MM-DD` |
| `item.feed_title` | Source feed title |
| `item.feed_url` | Source feed URL |
| `item.category` | Category from `feeds.yaml` |

Minimal custom template:

```html
<!doctype html>
<html lang="en">
  <body>
    <h1>My RSS Digest</h1>

    {% for item in items %}
      <article>
        <h2><a href="{{ item.url }}">{{ item.title }}</a></h2>
        <p>{{ item.feed_title }} · {{ item.published_display }}</p>
        <p>{{ item.summary }}</p>
      </article>
    {% endfor %}
  </body>
</html>
```

Grouped by category:

```html
{% for category, category_items in items_by_category.items() %}
  <h2>{{ category }}</h2>

  {% for item in category_items %}
    <p><a href="{{ item.url }}">{{ item.title }}</a></p>
  {% endfor %}
{% endfor %}
```

Email clients are strict.
Prefer inline styles over external CSS files.

## State

GitHub Actions commits seen post IDs to `state/feed-cache.json` on the
repository's default branch. Each fork maintains its own copy of that history.
Deduplication is **per repository, not per recipient**: changing the recipient
does not reset the history, and anyone sharing the same repository shares
its history. A new fork inherits any state already committed upstream; its
copy evolves independently after that.

In `per_entry` mode, the app saves each accepted post ID before sending the
next email. The workflow attempts to commit those checkpoints even if a
later send fails. Future runs skip IDs that were persisted. If Resend
accepted a send but its response or the saved checkpoint was lost, check
Resend activity and recover the saved state before retrying to avoid duplicates.

The owner-only Simon Willison trial uses separate state at
`state/simon-trial.json`.

## Local Development

Install dependencies:

```bash
make setup
```

Run tests:

```bash
make test
```

Run lint and formatting checks:

```bash
make lint
```

Preview a digest locally without a key:

```bash
make preview
```

`make run` sends real email only with explicit config opt-in and a securely provided environment key.

## Guided setup and activation

Use the portable repo-local skill at [`.agents/skills/rss-to-email-setup/SKILL.md`](.agents/skills/rss-to-email-setup/SKILL.md).
Ask your coding agent: “Use rss-to-email-setup to configure my fork.”
No hosted RSS service, ads or shared backend is involved.

Collect recipient, Resend sender and feed URLs interactively:

```bash
make onboard
```

Rerun to resume: blank answers retain existing settings, categories and templates.
`feeds.example.yaml` is a clean starting point if `feeds.yaml` is absent.
Email addresses and feeds in a public fork are public.
The CLI never asks for an API key and never enables delivery.

Preview locally without credentials or state writes (fetches your configured feeds):

```bash
make preview
```

Open `preview.html` in a browser. An empty digest writes no preview.

To test the whole local pipeline without a real recipient or provider key:

```bash
uv run --locked pytest -q tests/test_cli_integration.py
```

This starts one loopback RSS feed and uses a fake Resend client. It checks preview
rendering without a state write, one mock delivery, state persistence, and no
second delivery on the same item. It does not contact Resend, change your GitHub
workflow, or validate live inbox delivery.
To change timing, edit `schedule.frequency` (`hourly`, `daily`, `weekly`) and `schedule.hour_utc` (0–23), then synchronize:

```bash
make sync-schedule
```

Daily defaults to 14:00 UTC; weekly is Monday; hourly is minute zero.
GitHub uses the workflow cron, so commit both files together. The workflow rejects schedule drift.
GitHub schedules can be delayed, run only on the default branch, and may require enabling Actions in a fork; inactive public repositories may have schedules disabled.

Create a Resend sending key yourself after signing in at [API Keys](https://resend.com/api-keys); restrict it to your verified sending domain where possible.
A key cannot be provisioned without your account access and permission.
The shared `onboarding@resend.dev` sender is for testing **only to the email address associated with your Resend account**.
To send elsewhere, verify a domain you own and use an address on that domain; a personal Gmail sender is not a substitute.
See [Resend's test-domain restriction](https://resend.com/knowledge-base/403-error-resend-dev-domain).

After authenticating GitHub CLI, confirm `gh repo view` identifies **your fork**.
Run the following yourself in an interactive terminal and paste the key into its hidden prompt (replace OWNER/REPO):

```bash
gh secret set RESEND_API_KEY --repo OWNER/REPO
```

Do not pass a key using `--body`, shell assignments, chat, tracked files or command history.
The repository Settings → Secrets and variables → Actions UI is an alternative.
Check only secret names with `gh secret list --repo OWNER/REPO`; secret values are not readable.

For live activation, explicitly change `delivery_enabled: true`, review the config and workflow diff, commit and push to your fork's default branch, and enable Actions.
A manual workflow run sends a real email when new items exist; only dispatch when ready.
The first run selects up to `max_items` from the currently available feed entries, including older articles; later runs drain remaining unseen entries.
Your fork needs permission for Actions to push state; branch protection may require adjusting your own repository policy.

## Manual one-inbox smoke test

The separate **One-inbox Resend smoke test** workflow has no schedule and does
not read your production feed config or write digest state. It uses one fixed
synthetic item served over loopback. Selecting `simon` instead fetches up to five items from Simon Willison’s official full Atom feed.

1. In your private repository's Actions settings, set the variable
   `RESEND_TEST_RECIPIENT` to your **own Resend account email**.
   The workflow requires the exact same address as its `recipient` input and
   uses the sandbox sender `onboarding@resend.dev`. Do not use a shared inbox or
   put a personal address in a tracked workflow.
2. A render-only run needs no secret. For a live send, add a separate Resend
   test key under `RESEND_TEST_API_KEY` via the hidden GitHub CLI prompt or
   Actions secrets UI. The smoke workflow never reads `RESEND_API_KEY`.
3. Once the smoke workflow file is on the default branch, open it in Actions,
   select **Run workflow**, and enter only your approved inbox. Leave **send**
   unchecked for render-only verification, or explicitly check it for one
   real email. The scheduled digest does not need to be enabled.

A rerun of the same Actions run cannot send. The live step uses a run-specific
Resend idempotency key; a new manual dispatch is a new send. If acceptance
is unclear, check Resend activity and the inbox before starting a new run.

## One email per entry

Keep `digest.mode: digest` (the default) to batch new posts. Set `digest.mode: per_entry` to send each
unseen entry as a separate email, with the post title in the subject. `digest.max_items` caps emails per
poll in this mode, and `--dry-run preview.html` shows the first would-be email without sending.
The polling schedule is unchanged; a single run may send several emails, and a run with no unseen items sends none.
On a first run without state, entries already in the feed count as unseen.

## Delivery recovery

Sends are serialized and running sends are not canceled by a newer run.
State is saved only after Resend returns success and is committed on the actual default branch.
In per-entry mode, a run checkpoints after each accepted email, stops on the first error, and still attempts
to commit earlier checkpoints. Once those checkpoints are on the default branch, a later run skips those
entries and can try the remaining ones. If an attempt may have reached Resend but did not return a receipt,
check provider activity before rerunning.
An empty/disabled first run needs no state file.
If state persistence fails after sending, download the failed run's `digest-state` artifact and restore `state/feed-cache.json` on the default branch before rerunning.
Artifacts contain seen article IDs; access follows repository permissions and retention is seven days.

Delivery is not exactly once: a provider timeout, runner termination, state write failure or failed push can leave an accepted email without persisted state.
Check Resend activity before retrying an ambiguous failure; automatic send retries are intentionally absent.
Resend [idempotency keys](https://resend.com/changelog/idempotency-keys) expire after 24 hours and require identical payloads; this project does not yet persist an immutable send outbox, so it does not claim retry-safe provider deduplication.
Deleting state or changing item IDs can resend old articles. State currently grows with seen IDs.

### Owner-only Simon Willison sandbox trial

This repository can optionally check hourly and send a digest from Simon Willison’s full
Atom feed to the Resend account owner’s inbox. The separate sandbox workflow
is scoped to the original repository and remains opted out unless the
`RSS_SIMON_TRIAL_START` repository variable is set to an ISO 8601 instant with a
time zone. It ignores posts at or before that instant, so an initial run does
not replay older mail. It uses `RESEND_TEST_API_KEY`, `RESEND_TEST_RECIPIENT` and
`onboarding@resend.dev`; it does not affect fork setup, the regular workflow,
or its state and production credentials. It checks at minute 17 of each hour (UTC) and sends
nothing when there are no new posts. The compact email has a separate legend
for multi-post batches. The trial preserves HTTPS images from Simon’s static
host and Datasette screenshot paths; other remote images and embeds are stripped.
Remote images still depend on the recipient’s email client. Remove the trial variable or disable the
sandbox workflow to stop it. After an ambiguous send or state-push failure,
check provider activity and recover the trial state before retrying.
