---
title: Copilot Agent Usage Skill
description: Install and use the portable skill to report local GitHub Copilot usage
---

A custom skill for GitHub Copilot that provides insights into local Copilot model calls, tokens, AI Credits, and usage analytics for the current workspace.

## About

This repository contains a portable Copilot skill developed by Mykola Boiko for tracking and analyzing GitHub Copilot usage within VS Code workspaces. Its bundled Python reporter generates local reports without committing or publishing them.

## Features

- **Local Usage Tracking**: Summarize Copilot model calls and token usage for the workspace
- **Cost Analysis**: View AI Credits and discount calculations for workspace-local usage
- **Workspace-Focused**: Monitor usage specific to the current project, not account-wide billing

## Getting Started

You do not need to clone this repository or install a VS Code extension.

1. Download the [skill ZIP](./dist/copilot-agent-usage.zip) and extract it into `.github/skills/` in your destination workspace. The archive contains the `copilot-agent-usage` folder.
2. Open a new Copilot chat in that workspace.
3. Run `/copilot-agent-usage`, or ask Copilot to summarize the current workspace's local token and credit usage without committing anything.

Alternatively, copy the entire [copilot-agent-usage](./.github/skills/copilot-agent-usage/) source folder into `.github/skills/`.

To use the skill across workspaces on the same machine, install the folder in a user skill location offered by **Chat: Open Customizations** instead.

Python 3.11 or later and access to the local Copilot session store are required. No additional Python packages are needed. Do not copy historical reports or session data.

Reports are generated locally under `reports/copilot-agent-usage` with the following default layout:

| File or folder | Contents |
| --- | --- |
| `README.md` | Report index with monthly links and aggregate totals |
| `<yyyy-MM>.md` | Monthly usage summary with token, credit, and discount breakdowns |
| `dashboard.html` | Self-contained interactive dashboard with a UTC refresh timestamp |
| `model-prices.json` | Cached model prices and discount programs |
| `data/` | Per-call CSV ledgers |
| `data/<yyyy-MM>/` | Ledgers grouped by month |
| `data/<yyyy-MM>/<developer>.csv` | One developer's model calls, tokens, and credits for that month |

Monthly summaries and ledger folders are created for months with usage data. On the first run, Copilot asks permission to fetch public GitHub Docs prices if no cached price table is available.

See the [skill README](./.github/skills/copilot-agent-usage/README.md) for terminal commands, parameters, and troubleshooting.

### Price sources and updates

Model list prices come from GitHub Docs' [models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing) page. Discount programs come from its [individual billing and usage](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing) page.

Prices are not updated automatically. Normal runs reuse the cached `model-prices.json` table. To refresh prices and discount programs, ask Copilot:

> Run `/copilot-agent-usage` and refresh model prices from GitHub Docs.

The reporter uses `--refresh-prices` to fetch the public documentation; no session data is sent. If a refresh fails, it warns and keeps the existing cached table.

Previously priced ledger entries retain their original list prices. Charged credits come from Copilot's recorded usage, not from the price table.

## Usage

Use this skill when you need to:
- Check workspace-local Copilot model calls
- Review token consumption and AI Credits
- Analyze usage costs and available discounts
- Understand Copilot usage patterns for a specific project

> **Note**: This skill is designed for workspace-level insights only. For account-wide billing and usage, refer to your GitHub Copilot settings.

## Agent Usage Report

The skill provides an interactive dashboard, Markdown summaries, and CSV ledgers.

### Interactive Dashboard

- Open a self-contained HTML dashboard locally without a web server.
- Switch chart metrics between charged credits, USD, total tokens, and API calls.
- View charged credits, charged USD, total tokens, API calls, sessions, discount amounts and percentages, average credits per call, and cache-hit percentage.
- Filter by month, date range, developer, model, agent, and agent kind.
- Search sessions by session ID, model, or agent.
- Explore stacked daily charts by model and cumulative usage charts.
- Compare model shares in a donut chart.
- View usage breakdowns by model, agent, developer, Azure Boards work item (PBI), and task.
- Inspect the token mix: uncached input, cache reads, cache writes, and output.
- Explore activity by weekday and hour in local time.
- Click chart bars, breakdown rows, or heatmap cells to drill down; remove filter chips or reset all filters.
- Show or hide model series through the daily chart legend and inspect values in hover tooltips.
- View session-level calls, tokens, credits, and USD; sort by session, date, top model, calls, tokens, or credits.
- Export the currently filtered call data as CSV.
- Toggle light and dark themes.
- Check the UTC last-updated timestamp; reload the page after rerunning the reporter.

![Interactive Copilot agent usage dashboard with dynamic charts and analytics](./img/agent_dashboard.png "Agent Dashboard")

### Text Reports and CSV Ledgers

- Browse the report index for monthly links and aggregate totals across available months.
- View monthly session and call counts, uncached input tokens, cache-read tokens, cache-write tokens, output tokens, and total tokens.
- Compare list-price credits, charged credits, charged USD, discount credits, and discount percentages.
- Review discounts grouped by program, including calls without discounts.
- Read breakdowns by day, developer, agent and kind, model, Azure Boards work item, and task.
- Inspect combined day, agent, and model tables.
- Review task summaries with their dates, developers, agents, models, calls, tokens, and costs.
- Attribute usage to Azure Boards IDs recorded in sessions, splitting tokens and credits evenly when a call has multiple IDs.
- Review recorded price-table changes, newly added models, repricing, and discount-program changes for each month.
- Identify models without a configured list price.
- Keep per-developer, per-month CSV ledgers with per-call timestamps, session IDs, model and agent details, token counts, credits, discounts, duration, and work-item IDs.
- Retain existing ledger calls across reruns and preserve their original list prices.
- Show a project breakdown when retained ledger data spans multiple projects.
- Optionally use the reporter's `--releases-repo` argument to attribute calls without explicit work-item IDs to UAT release commits.

#### Monthly Overview

![Agent usage report - monthly totals and program discounts](./img/agent_usage.png "Monthly Report")

#### Detailed Breakdowns

The skill provides comprehensive breakdowns by multiple dimensions:

![Agent usage breakdown by day, developer, agent, model, work item, and task](./img/agent_usage_1.png "Detailed Breakdowns")

#### Price and Model Changes

Track model pricing updates and newly available AI models:

![Agent usage showing task details and price table changes](./img/agent_usage_2.png "Price Changes")

## Development

The [skill package](./.github/skills/copilot-agent-usage/) contains everything needed to run the reporter. Repository-level [tests](./tests/) are for development and are not needed to use the skill.

## Author

**Mykola Boiko** (@grossvaternick)

## License

This project is licensed under the **MIT License** — see the [LICENSE](./LICENSE) file for details.

You are free to use, modify, and distribute this software with attribution.
