# `OpenSpec` Tracker

An AI agent skill that visualizes and tracks [OpenSpec SDD](https://github.com/nicepkg/openspec) project changes, task progress, and completion status. Generates multi-format reports (HTML / ASCII / Markdown / JSON) with i18n support.

## Features

- **Zero dependencies** — runs on Python 3.8+ standard library only
- **Multi-format output** — interactive HTML dashboard, ASCII table, Markdown, JSON
- **i18n** — English and Chinese built-in; extensible via JSON files
- **Cross-platform** — works on Windows (PowerShell), macOS, and Linux (Bash)
- **Multi-agent support** — compatible with Codex, Claude, and Cursor

## Installation

### Codex (recommended)

Install directly from GitHub — no marketplace submission required:

```bash
# Via repo + path
codex install-skill --repo photowey/openspec-tracker --path .

# Or via URL
codex install-skill --url https://github.com/photowey/openspec-tracker
```

The skill is installed to `~/.codex/skills/openspec-tracker/`.

### Claude

Clone the repo into Claude's skills directory:

```bash
git clone https://github.com/photowey/openspec-tracker.git ~/.claude/skills/openspec-tracker
```

### Cursor

Clone the repo into Cursor's skills directory:

```bash
git clone https://github.com/photowey/openspec-tracker.git ~/.cursor/skills/openspec-tracker
```

### Manual (any platform)

```bash
git clone https://github.com/photowey/openspec-tracker.git
cp -r openspec-tracker ~/.codex/skills/   # or ~/.claude/skills/ or ~/.cursor/skills/
```

## Quick Start

### Via AI agent (natural language)

Once installed, tell your AI agent:

- *"Track my OpenSpec changes"*
- *"Show progress as ASCII table"*
- *"Generate an HTML report and save it"*

### Via CLI (direct execution)

```bash
# Scan current directory, print ASCII table
python scripts/main.py --format ascii

# Scan a specific project, save HTML report
python scripts/main.py --path /path/to/project --save-dir dist/report

# Single self-contained HTML file
python scripts/main.py --single-file --save report.html

# JSON output for CI/CD pipelines
python scripts/main.py --format json

# Chinese interface
python scripts/main.py --lang zh_CN
```

**Wrapper scripts** are also available:

```bash
# Bash (Unix/macOS)
scripts/track.sh -p /path/to/project -f ascii

# PowerShell (Windows)
scripts/track.ps1 -Path C:\project -Format html -Save report.html
```

## CLI Parameters

| Flag | Description | Default |
|------|-------------|---------|
| `--path`, `-p` | Project root containing `openspec/` | `.` |
| `--format`, `-f` | `html` \| `ascii` \| `markdown` \| `json` | `html` |
| `--save`, `-s` | Save output to a file | — |
| `--save-dir` | Save output under a directory as `report.html` | — |
| `--single-file` | Self-contained HTML (inlines CSS/JS/data) | — |
| `--asset-mode` | `split-files` \| `single-file` | `split-files` |
| `--lang`, `-l` | `en` \| `zh_CN` | auto-detect |

## Expected Project Structure

The scanner expects an OpenSpec SDD project layout:

```
your-project/
└── openspec/
    ├── changes/
    │   ├── 2026-03-01-add-payments/
    │   │   ├── proposal.md          ← required
    │   │   ├── tasks.md             ← checkbox task list
    │   │   └── specs/billing/spec.md
    │   └── archive/                 ← archived changes
    ├── specs/
    │   └── billing/spec.md
    └── config.yaml                  ← optional
```

### Task format in `tasks.md`

```markdown
## Backend Tasks

- [x] 1.1 Implement payment API
- [ ] 1.2 Add webhook handler
- [x] 1.3 Write unit tests

## Frontend Tasks

- [ ] 2.1 Create checkout page
- [ ] 2.2 Add payment form validation
```

Supported markers: `[x]`, `[ ]`, `<input checked>`, `<input type="checkbox">`

## Skill Directory Structure

```
openspec-tracker/
├── SKILL.md              # AI agent instructions (read by Codex/Claude/Cursor)
├── README.md             # Human documentation (this file)
├── agents/
│   └── openai.yaml       # UI metadata for skill lists
├── scripts/
│   ├── main.py           # CLI entrypoint
│   ├── parser.py          # Project scanner & task parser
│   ├── report.py          # Report renderers
│   ├── utils.py           # i18n, templates, formatting
│   ├── track.sh           # Bash wrapper
│   └── track.ps1          # PowerShell wrapper
├── assets/
│   ├── templates/         # HTML report shell, CSS, JS
│   └── i18n/              # Translation files (en, zh_CN)
└── tests/
    ├── test_parser.py     # Parser tests
    └── test_report.py     # Report rendering tests
```

## Adding Languages

1. Copy `assets/i18n/en.json` to `assets/i18n/<lang_code>.json`
2. Translate all values (keep keys unchanged)
3. Use `--lang <lang_code>` or let it auto-detect from system locale

## Running Tests

```bash
python -m pytest tests/ -v
```

## License

Apache-2.0
