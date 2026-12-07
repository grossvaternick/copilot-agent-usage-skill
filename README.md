# Copilot Agent Usage Skill

A custom skill for GitHub Copilot that provides insights into local Copilot model calls, tokens, AI Credits, and usage analytics for the current workspace.

## About

This repository contains a Copilot SDK extension developed by Mykola Boiko for tracking and analyzing GitHub Copilot usage within VS Code workspaces. The skill helps developers monitor their Copilot consumption without committing or publishing a formal report.

## Features

- **Local Usage Tracking**: Summarize Copilot model calls and token usage for the workspace
- **Cost Analysis**: View AI Credits and discount calculations for workspace-local usage
- **Workspace-Focused**: Monitor usage specific to the current project, not account-wide billing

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

This repository is structured as a Copilot custom skill plugin and includes:
- `.github/` - GitHub workflows, instructions, and agent definitions
- Skill implementations and configurations

## Getting Started

1. Clone or download this repository
2. Add it to your VS Code Copilot extensions
3. Use the skill within your Copilot conversations

## Author

**Mykola Boiko** (@grossvaternick)

## License

This project is licensed under the **MIT License** — see the [LICENSE](./LICENSE) file for details.

You are free to use, modify, and distribute this software with attribution.
