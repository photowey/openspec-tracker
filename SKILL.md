---
name: openspec-tracker
description: |
  Visualize and track OpenSpec project changes, task progress, and completion status.
  Use when working with any project that follows the OpenSpec SDD (Spec-Driven Development) framework:
  - Scanning project changes in openspec/changes/
  - Parsing task completion from tasks.md files
  - Generating progress reports (HTML/ASCII/Markdown/JSON)
  - Monitoring feature implementation status

  Triggers: "track my OpenSpec", "show progress", "generate report", "openspec status"
---

# OpenSpec Tracker

Track OpenSpec SDD project changes and task progress with multi-format reports.

## Quick Start

| Command | Description |
|---------|-------------|
| `Track my OpenSpec changes` | Generate HTML report (use `--save` to write a file) |
| `Show me ASCII table of status` | Terminal table output |
| `Save report to openspec.html` | Generate and save HTML |

## Skill Structure

```
openspec-tracker/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── scripts/
│   ├── main.py          # CLI entrypoint
│   ├── parser.py         # OpenSpec project scanner and task parser
│   ├── report.py         # Report renderers (HTML/ASCII/Markdown/JSON)
│   ├── utils.py          # i18n, template loading, status formatting
│   ├── track.sh          # Bash convenience wrapper
│   └── track.ps1         # PowerShell convenience wrapper
├── assets/
│   ├── templates/        # HTML report shell, CSS, and JS
│   │   ├── report.html
│   │   ├── report.css
│   │   └── report.app.js
│   └── i18n/             # Translation files
│       ├── en.json
│       └── zh_CN.json
└── tests/
    ├── test_parser.py
    └── test_report.py
```

## Script Usage

Run `scripts/main.py` with Python 3.8+. No external dependencies required.

```bash
python scripts/main.py                                          # scan current dir
python scripts/main.py --path /path/to/project --save report.html
python scripts/main.py --save-dir dist/openspec-tracker         # split-files mode
python scripts/main.py --format html --single-file --save r.html
python scripts/main.py --format ascii
python scripts/main.py --format json
python scripts/main.py --lang zh_CN                             # Chinese UI
```

Or use the wrapper scripts:

```bash
# Bash (Unix/macOS)
scripts/track.sh -p /path/to/project -f html -s report.html

# PowerShell (Windows)
scripts/track.ps1 -Path C:\project -Format html -Save report.html
```

### Parameters

| Flag | Description | Default |
|------|-------------|---------|
| `--path`, `-p` | Project root containing `openspec/` | `.` |
| `--format`, `-f` | `html`, `ascii`, `markdown`, `json` | `html` |
| `--save`, `-s` | Save output to a file | — |
| `--save-dir` | Save output under a directory as `report.html` | — |
| `--single-file` | Self-contained HTML (inlines CSS/JS/data) | — |
| `--asset-mode` | `split-files` or `single-file` | `split-files` |
| `--lang`, `-l` | `en` or `zh_CN` | auto-detect |
| `--open` | Open report in browser immediately after saving | — |
| `--no-open` | Do not open or prompt to open browser | — |

### Output Formats

| Format | Flag | Use Case |
|--------|------|----------|
| HTML | `--format html` | Browser viewing, presentations |
| ASCII | `--format ascii` | Quick terminal review |
| Markdown | `--format markdown` | Team documentation |
| JSON | `--format json` | CI/CD integration |

### Saving and Browser Behavior

- HTML output is **not saved** unless `--save` or `--save-dir` is provided.
- If a user asks for an HTML report without specifying a location, default to `--save-dir dist/openspec-tracker` or ask them where to save.
- `--single-file` creates a self-contained HTML; `split-files` (default) writes HTML plus separate asset files.

Browser open logic after saving an HTML report:
- `--open` → open immediately, no prompt.
- `--no-open` → skip entirely.
- Neither flag → prompt the user in interactive terminals; skip in non-interactive environments.

When deciding which flag to pass:
- User says "generate and open the report" or "show me the report" → use `--open`.
- User says "save the report" without mentioning viewing → omit both flags (will prompt if interactive).
- Running as part of an automated pipeline or batch workflow → use `--no-open`.

## OpenSpec Project Layout

The scanner expects this directory structure under the project root:

```
openspec/
├── changes/
│   ├── <feature>/
│   │   ├── proposal.md        # required for detection
│   │   ├── tasks.md           # checkbox task list
│   │   ├── design.md          # optional
│   │   └── specs/<name>/spec.md
│   └── archive/               # archived changes
├── specs/
│   └── <domain>/spec.md
└── config.yaml                # optional project config
```

### Task Format in `tasks.md`

Recognized checkbox markers:

- `[x]` / `[X]` — completed
- `[ ]` — not started
- `<input checked>` — completed (legacy HTML)
- `<input type="checkbox">` — not started (legacy HTML)

Task items must start with `-` or `*` followed by a checkbox. Section headings (`##`, `###`) group tasks. Hierarchical numbering (`1`, `1.1`, `1.1.1`) is supported.

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "No OpenSpec project found" | Ensure `--path` points to the root containing `openspec/` |
| Changes missing from report | Each change directory needs `proposal.md` |
| Tasks not detected | Verify `tasks.md` uses `- [ ]` or `* [ ]` lines |
| HTML output not saved | Pass `--save` or `--save-dir` |
| HTML assets missing | Keep HTML and asset files together; or use `--single-file` |
| `config.yaml` not reflected | File must use simple `key: value` YAML syntax |

## Adding Languages

Create `assets/i18n/<lang_code>.json` following the structure in `assets/i18n/en.json`. All keys from `en.json` should be present. The language is auto-detected from the system locale, or set with `--lang <code>`.

## Customizing Templates

The HTML report renders from `assets/templates/report.html` (shell), `assets/templates/report.css` (styles), and `assets/templates/report.app.js` (client logic). Placeholders like `{title}`, `{total_changes}`, etc. are replaced at build time. In `split-files` mode, CSS/JS/data are written as separate files; in `single-file` mode everything is inlined.
