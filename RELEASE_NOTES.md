# Release Notes - v1.0.1

**Release Date**: December 7, 2026

## Overview

v1.0.1 is the first stable release of the **Copilot Agent Usage Skill** — a comprehensive solution for tracking and analyzing GitHub Copilot usage at the workspace level. This release includes core functionality for monitoring model calls, token consumption, AI Credits, and usage patterns with detailed analytics and visualizations.

---

## ✨ What's New

### 🎯 Core Features

#### 1. **Local Copilot Usage Tracking**
- Summarize GitHub Copilot model calls, tokens, and AI Credits for your workspace
- Monitor usage without committing or publishing reports
- Track usage by multiple dimensions: developer, agent, model, task, and work item

#### 2. **Interactive Dashboard**
- **New**: Self-contained `dashboard.html` with rich interactive visualizations
- Switch between credits, USD, tokens, and calls metrics
- Multiple chart types: stacked daily, cumulative charts, and heatmap views
- Filter and drill-down capabilities by:
  - Month and date range
  - Developer name
  - AI model
  - Agent type
  - Work item (PBI) and task
- Export filtered data as CSV
- Light and dark theme support
- Embedded session context (task titles, Azure Boards IDs)

#### 3. **Comprehensive Analytics**
- **Monthly Summary Reports**: Markdown-formatted monthly ledger totals
- **Per-Developer Ledgers**: CSV export with per-developer usage breakdowns
- **Price Tracking**: Monitor model pricing changes and newly available AI models
- **Aggregate Metrics**: Call counts, total tokens, AI Credits charged, and discounts applied

#### 4. **GitHub Issues Integration**
- Support for tracking GitHub issue references in usage analytics
- Associate Copilot sessions with specific GitHub issues
- Track issue-specific usage patterns and costs

### 📋 Documentation

#### Updated Setup Instructions
- Easy-to-follow skill setup and usage guide
- Clear prerequisites and quick-start steps
- Comprehensive parameter documentation
- Troubleshooting section

#### Improved README
- Added visual examples with screenshots
- Usage scenario documentation
- Feature highlights with practical examples
- Clear author attribution and license information

---

## 🔧 Technical Details

### Prerequisites
- **Python 3.11 or later** (required)
- Access to local Copilot session store (`~/.copilot/session-store.db`)
- Read-only access to `~/.copilot/session-state`

### Output Files

The skill generates the following files in `reports/copilot-agent-usage/`:

| File | Purpose |
|------|---------|
| `README.md` | Index with links to all monthly summaries and aggregate tables |
| `<yyyy-MM>.md` | Monthly ledger with totals by dimension |
| `dashboard.html` | Interactive visualization dashboard (self-contained) |
| `data/<yyyy-MM>/` | Per-developer CSV ledgers |
| `model-prices.json` | Model pricing reference table |

### Command-Line Options

```bash
python agent-usage-report.py \
  --workspace-root <path>              # Workspace directory
  --output <path>                      # Output directory
  --month yyyy-MM                      # Optional: specific month
  --refresh-prices                     # Optional: update from GitHub Docs
  --prices <table>                     # Optional: custom price table
```

### Key Design Principles

✅ **Non-invasive**: Does not stage, commit, push, or modify repository  
✅ **Private**: Reads from local session store only; no data transmission  
✅ **Flexible**: Works in both single and multi-root workspaces  
✅ **Standalone**: Dashboard is self-contained (no external dependencies)  
✅ **Secure**: Keeps session data local; price refresh is public GitHub Docs only  

---

## 🐛 Bug Fixes & Improvements

- Cleaned up project documentation and removed internal references
- Improved README clarity and visual organization
- Enhanced error handling in the reporter script
- Better Windows/macOS/Linux path compatibility
- Fixed LF/CRLF line ending consistency

---

## 📦 Build & Deployment

### Repository Structure
```
.
├── .github/
│   ├── skills/copilot-agent-usage/      # Skill package
│   │   ├── SKILL.md                     # Skill metadata
│   │   ├── README.md                    # Setup guide
│   │   └── scripts/agent-usage-report.py # Reporter implementation
│   ├── workflows/                       # CI/CD workflows
│   └── ...
├── LICENSE                              # MIT License
├── README.md                            # Project documentation
└── ...
```

### License
Licensed under the **MIT License** — Free to use, modify, and distribute with attribution.

---

## 🚀 Getting Started

### Quick Start

1. **Install the Skill**
   ```
   Add this repository to your VS Code Copilot extensions
   ```

2. **Run the Reporter**
   ```powershell
   python ./scripts/agent-usage-report.py \
     --workspace-root "C:\path\to\workspace" \
     --output "C:\path\to\workspace\reports\copilot-agent-usage"
   ```

3. **View Results**
   - Open `reports/copilot-agent-usage/README.md` for summaries
   - Open `reports/copilot-agent-usage/dashboard.html` in your browser for interactive analytics

### Within GitHub Copilot

Use this skill in your Copilot conversations with commands like:
- "Summarize my Copilot usage for this workspace"
- "Show me my AI Credits usage for the month"
- "Analyze my token consumption by model"

---

## 📊 Sample Output

The dashboard provides:
- **Daily Usage Charts**: Stacked and cumulative views
- **Heatmap Analysis**: Weekday/hour breakdown
- **Dimension Filters**: Developer, model, agent, work item, task
- **Data Export**: CSV download for external analysis
- **Session Details**: Task titles and Azure Boards IDs (kept local)

---

## 🔮 Known Limitations & Future Work

### Current Limitations
- Workspace-level reporting only (no account-wide billing data)
- Requires local Python 3.11+
- Dashboard best viewed in modern browsers (Chrome, Firefox, Safari, Edge)

### Future Enhancements
- Multi-workspace aggregation
- Real-time usage monitoring
- Integration with more issue tracking systems
- Customizable report templates
- Performance optimization for large datasets

---

## 🙏 Credits & Thanks

**Author**: Mykola Boiko (@grossvaternick)

**Repository**: [grossvaternick/copilot](https://github.com/grossvaternick/copilot)

---

## 📝 Notes for Users

### Privacy & Security
- All data remains local in your workspace
- No session information is transmitted
- Price refresh only fetches public GitHub documentation
- Dashboard can be safely shared (contains no sensitive session details by default)

### Best Practices
1. Keep `reports/copilot-agent-usage/` out of version control (add to `.gitignore`)
2. Review reports before sharing with others
3. Run monthly reports for best trend analysis
4. Use price refresh (`--refresh-prices`) when model pricing changes

### Support & Feedback
If you encounter issues:
1. Check the **Troubleshooting** section in SKILL.md
2. Verify Python 3.11+ is installed and accessible
3. Ensure session store file exists (`~/.copilot/session-store.db`)
4. Review command-line parameters match your environment

---

## 📄 Version Information

| Component | Version |
|-----------|---------|
| Release | v1.0.1 |
| Python Requirement | 3.11+ |
| License | MIT |
| Repository | grossvaternick/copilot |
| Release Date | December 7, 2026 |

---

**Thank you for using the Copilot Agent Usage Skill! Happy tracking! 📈**
