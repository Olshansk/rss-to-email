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

## Quick Start

Fork the repo, add a Resend key, edit `feeds.yaml`, and run the GitHub Action.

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

1. Installs dependencies with `uv`.
2. Fetches your RSS feeds.
3. Sends one digest email through Resend.
4. Commits `state/feed-cache.json` so old items do not resend.

The default schedule is in `.github/workflows/digest.yml`.

```yaml
on:
  schedule:
    - cron: "0 14 * * *"
```

GitHub cron uses UTC.
Change the cron when you want a different delivery time.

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

State is stored in git at `state/feed-cache.json`.

There is no database.
The state file contains seen item IDs, which makes the automation inspectable, portable, and fork-friendly.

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

Send a digest locally:

```bash
RESEND_API_KEY=... make run
```
