.DEFAULT_GOAL := help

.PHONY: help
help: ## Show available targets
	@printf "\n\033[1m\033[36mRSS-to-Email targets\033[0m\n\n"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'
	@printf "\n"

.PHONY: setup
setup: ## Install dependencies with uv
	uv sync

.PHONY: run
run: ## Run the digest sender
	uv run rss-to-email

.PHONY: test
test: ## Run tests
	uv run pytest

.PHONY: lint
lint: ## Run ruff lint and format checks
	uv run ruff check .
	uv run ruff format --check .
	uv run python -m rss_to_email.setup --check

.PHONY: format
format: ## Auto-fix lint issues and format code
	uv run ruff check --fix .
	uv run ruff format .

.PHONY: check
check: lint test ## Run all local checks

.PHONY: onboard
onboard: setup ## Collect email and feeds locally, preserving existing settings
	uv run python -m rss_to_email.setup

.PHONY: sync-schedule
sync-schedule: ## Copy feeds.yaml schedule into the GitHub workflow
	uv run python -m rss_to_email.setup --sync-only

.PHONY: preview
preview: ## Fetch feeds and write preview.html without sending or changing state
	uv run rss-to-email --dry-run preview.html

.PHONY: preview-usage
preview-usage: ## Render the Resend report with offline sample numbers
	uv run python -m rss_to_email.usage_report --preview usage-preview.html

FEED ?= hacker-news
.PHONY: preview-feed
preview-feed: ## Preview personal feed (FEED=hacker-news, simon, drew, openai, vitalik)
	uv run python -m rss_to_email.personal --preview "$(FEED)"
