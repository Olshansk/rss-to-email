# RSS-to-Email

**Get the blogs you follow in your inbox.** Turn RSS and Atom feeds into a digest or one email per post. Your GitHub fork runs the schedule, your Resend account sends the mail, and your repo keeps track of what it sent. No separate server or shared feed-reader account.

| Digest | One post |
| --- | --- |
| ![Two Simon Willison posts in a digest, with a linked contents list and separate gray cards divided by white space](docs/images/simon-digest.png) | ![One Simon Willison post with its date and source directly below the title](docs/images/simon-single.png) |

*Local previews of the default template with excerpts from [Simon Willison’s Weblog](https://simonwillison.net/). Inbox rendering can vary by client.*

## Quick start: preview without sending anything

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Make. Fork the repo on GitHub, then:

```bash
git clone https://github.com/YOUR_USERNAME/rss-to-email.git
cd rss-to-email
make setup
make preview
```

Open `preview.html`. The sample config is ready to render. You don't need a Resend account, a key, or a sending domain to preview, and this command doesn't send mail or update seen state. If your configured feeds have no unseen posts, it won't write a new preview.

Run `make onboard` to enter your own feed URLs and addresses. You can press Enter to keep the address placeholders while previewing. To try the feed in the screenshots, use `https://simonwillison.net/atom/everything/`. The default schedule is daily at 14:00 UTC; set `digest.mode: per_entry` for [one email per post](#one-email-per-entry).

### Use a coding agent?

Point it to the repo-local [RSS-to-email setup skill](.agents/skills/rss-to-email-setup/SKILL.md). No separate skill install is required to give an agent the file path.

```text
Read .agents/skills/rss-to-email-setup/SKILL.md and use it to set up this fork.
Use the feeds I specify and show me preview.html. Leave delivery disabled.
```

## Turn on email when you're ready

**Optional: test one email first.** The [one-inbox smoke test](#manual-one-inbox-smoke-test) uses Resend's sandbox to send only to the email associated with your Resend account. It doesn't enable the regular schedule or touch digest state.

1. [Verify a sending domain you own](https://resend.com/domains) and set `email.from` to an address on it. Set `email.to` to your destination inbox.
2. Create a [Resend sending key](https://resend.com/api-keys). Save it as the `RESEND_API_KEY` repository secret in **Settings → Secrets and variables → Actions**. Never commit it.
3. Run `make sync-schedule` if you changed timing, set `delivery_enabled: true`, review the diff, and push to your fork’s default branch. Enable Actions on the fork if needed.
4. In **Actions → Send RSS Digest**, choose **Run workflow**, or wait for the schedule. The first run can deliver older articles still in the feeds, up to `digest.max_items`.

**Privacy:** Anything in a public fork is public, including tracked inbox addresses and feed URLs, and article URLs recorded in state. Keep personal config and history in a private copy if you don't want them exposed.

[Config example](feeds.example.yaml) · [Setup reference](#setup-reference) · [How deduplication works](#state) · [Delivery recovery](#delivery-recovery)

## Make the email yours

Coming from Blogtrottr? Its single-post emails can include the byline, full UTC timestamp, ads, and an account footer. RSS-to-Email doesn't add ads or an account footer. The default puts the date and feed name directly below the title and gives batches a linked contents list, with plain white space before and between gray post cards. Set `per_entry` if you prefer one message for every post. The source label is the feed title, not a separately parsed author byline.

```yaml
digest:
  mode: digest             # digest or per_entry
  template: minimal        # minimal, hackernews, dark, or your own
  show_legend: true        # minimal: linked contents for batches of 2+ posts
  show_publish_time: false # minimal: add the publish time in UTC
  card_gap_px: 20          # minimal: whitespace before/between cards
```

The email keeps useful publisher formatting (links, lists, quotes, code) while sanitizing HTML and removing embeds and remote tracking images in the default template. It does not reproduce the publisher's complete page.

### Customize the HTML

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

## Local development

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

## Setup reference

Edit `feeds.yaml` directly or run `make onboard` again. Blank answers keep your existing settings and feed categories. Use [`feeds.example.yaml`](feeds.example.yaml) as a starting point.

To change timing, edit `schedule.frequency` (`hourly`, `daily`, or `weekly`) and `schedule.hour_utc` (0–23), then run `make sync-schedule`. Weekly runs on Monday; hourly runs on the hour. Review and commit the matching change to `.github/workflows/digest.yml` with your config. GitHub runs scheduled workflows on the default branch and may delay runs or disable schedules on inactive public forks.

If you prefer GitHub CLI to the repository settings, first confirm that `gh repo view` points to **your fork**. Let the CLI prompt you interactively for the secret:

```bash
gh secret set RESEND_API_KEY --repo YOUR_USERNAME/rss-to-email
```

Don't paste the key into command arguments, config, chat, or tracked files. `gh secret list --repo YOUR_USERNAME/rss-to-email` can verify the secret name, not its value.

Your fork needs to let Actions commit seen state to the default branch. If branch protection prevents that write, address it before enabling delivery rather than repeatedly dispatching runs.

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
not replay older mail. It uses `RESEND_TEST_API_KEY` and `RESEND_TEST_RECIPIENT`, with a
display name of **RSS-to-Email** on `onboarding@resend.dev`; it does not affect fork setup, the regular workflow,
or its state and production credentials. It checks at minute 17 of each hour (UTC) and sends
nothing when there are no new posts. The compact email has a separate legend
for multi-post batches. The trial preserves HTTPS images from Simon’s static
host and Datasette screenshot paths; other remote images and embeds are stripped.
Remote images still depend on the recipient’s email client. Remove the trial variable or disable the
sandbox workflow to stop it. After an ambiguous send or state-push failure,
check provider activity and recover the trial state before retrying.
