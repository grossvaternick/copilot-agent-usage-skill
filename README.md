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

1. Copy the entire [copilot-agent-usage](./.github/skills/copilot-agent-usage/) folder into `.github/skills/` in your destination workspace.
2. Open a new Copilot chat in that workspace.
3. Run `/copilot-agent-usage`, or ask Copilot to summarize the current workspace's local token and credit usage without committing anything.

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

Here's a sample of the usage analytics this skill provides:

### Interactive Dashboard

![Interactive Copilot agent usage dashboard with dynamic charts and analytics](./img/agent_dashboard.png "Agent Dashboard")

### Monthly Overview  

![Agent usage report - monthly totals and program discounts](./img/agent_usage.png "Monthly Report")

### Detailed Breakdowns

The skill provides comprehensive breakdowns by multiple dimensions:

![Agent usage breakdown by day, developer, agent, model, work item, and task](./img/agent_usage_1.png "Detailed Breakdowns")

### Price and Model Changes

Track model pricing updates and newly available AI models:

![Agent usage showing task details and price table changes](./img/agent_usage_2.png "Price Changes")

## Development

The [skill package](./.github/skills/copilot-agent-usage/) contains everything needed to run the reporter. Repository-level [tests](./tests/) are for development and are not needed to use the skill.

## Author

**Mykola Boiko** (@grossvaternick)

## License

This project is licensed under the **MIT License** — see the [LICENSE](./LICENSE) file for details.

You are free to use, modify, and distribute this software with attribution.
