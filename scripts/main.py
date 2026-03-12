#!/usr/bin/env python3
"""
OpenSpec Tracker command-line entrypoint.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.resolve()
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from parser import scan_openspec_project
from report import (
    build_report_artifacts,
    render_ascii_table,
    render_html_report,
    render_json_output,
    render_markdown_report,
)
from utils import get_language, load_i18n


def build_argument_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser with all supported flags."""
    parser = argparse.ArgumentParser(
        description="OpenSpec Tracker - track OpenSpec project changes and progress",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  %(prog)s
  %(prog)s --path /path/to/project
  %(prog)s --lang zh_CN
  %(prog)s --format ascii
  %(prog)s --save report.html
  %(prog)s --save-dir dist/openspec-tracker
  %(prog)s --single-file --save report.html""",
    )
    parser.add_argument("--path", "-p", default=".", help="OpenSpec project path")
    parser.add_argument("--lang", "-l", choices=["zh_CN", "en"], default=None, help="UI language")
    parser.add_argument(
        "--format",
        "-f",
        choices=["ascii", "markdown", "html", "json"],
        default="html",
        help="Output format",
    )
    parser.add_argument(
        "--asset-mode",
        choices=["split-files", "single-file"],
        default="split-files",
        help="HTML asset output mode",
    )
    parser.add_argument(
        "--single-file",
        action="store_true",
        help="Generate a single self-contained HTML file",
    )
    parser.add_argument("--save", "-s", metavar="FILE", help="Save output to a file")
    parser.add_argument(
        "--save-dir",
        metavar="DIR",
        help="Save output to a directory as DIR/report.html",
    )
    open_group = parser.add_mutually_exclusive_group()
    open_group.add_argument(
        "--open",
        action="store_true",
        default=None,
        help="Open the report in browser after saving (skip prompt)",
    )
    open_group.add_argument(
        "--no-open",
        action="store_true",
        default=None,
        help="Do not open the report in browser after saving",
    )
    return parser


def normalize_args(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    """Apply argument constraints and shortcuts (e.g. --single-file sets asset mode)."""
    if args.single_file:
        args.asset_mode = "single-file"
    if args.save and args.save_dir:
        parser.error("--save and --save-dir cannot be used together")

    if getattr(args, "open", None):
        args.explicit_open = True
    elif getattr(args, "no_open", None):
        args.explicit_open = False
    else:
        args.explicit_open = None


def resolve_save_path(args: argparse.Namespace) -> Path | None:
    """Resolve the output file path from --save or --save-dir, or None if not saving."""
    if args.save_dir:
        return Path(args.save_dir).resolve() / "report.html"
    if args.save:
        return Path(args.save).resolve()
    return None


def validate_input_path(path: Path, translations: dict) -> None:
    """Verify the project path exists and is a directory; exit with error if not."""
    if not path.exists():
        message = translations.get("error_path_not_found", "Error: Path not found: {path}")
        print(message.format(path=path), file=sys.stderr)
        raise SystemExit(1)
    if not path.is_dir():
        message = translations.get("error_not_directory", "Error: Path is not a directory: {path}")
        print(message.format(path=path), file=sys.stderr)
        raise SystemExit(1)


def load_project(path: Path, translations: dict):
    """Scan the project directory for an OpenSpec structure; exit if not found."""
    project = scan_openspec_project(path)
    if project:
        return project
    message = translations.get("error_no_openspec", "Error: No OpenSpec project found: {path}")
    print(message.format(path=path), file=sys.stderr)
    raise SystemExit(1)


def render_output(args: argparse.Namespace, project, lang: str, save_path: Path | None):
    """Render the report in the requested format; returns (content, artifacts_or_none)."""
    if args.format == "markdown":
        return render_markdown_report(project), None
    if args.format == "json":
        return render_json_output(project), None
    if args.format == "html":
        artifacts = build_report_artifacts(
            project,
            base_name=save_path.stem if save_path else "report",
            asset_mode=args.asset_mode,
        )
        html = render_html_report(project, lang, report_assets=artifacts, asset_mode=args.asset_mode)
        return html, artifacts
    return render_ascii_table(project, lang), None


def write_report_files(
    save_path: Path,
    content: str,
    artifacts: dict | None,
    asset_mode: str,
) -> tuple[list[Path], list[Path]]:
    """Write the HTML report and companion asset files to disk.

    Returns (saved_paths, removed_legacy_paths).
    """
    save_path.parent.mkdir(parents=True, exist_ok=True)
    save_path.write_text(content, encoding="utf-8")

    saved_paths: list[Path] = [save_path]
    removed_paths: list[Path] = []

    if artifacts:
        if asset_mode == "split-files":
            for artifact_key in ("summary", "active_changes", "archived_changes", "specs"):
                artifact_path = save_path.with_name(artifacts["manifest"][artifact_key])
                artifact_path.write_text(
                    json.dumps(artifacts[artifact_key], ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                saved_paths.append(artifact_path)

            for asset_key in ("style", "app_script"):
                asset_path = save_path.with_name(artifacts["manifest"][asset_key])
                asset_path.write_text(artifacts[asset_key], encoding="utf-8")
                saved_paths.append(asset_path)

            manifest_path = save_path.with_name(artifacts["manifest"]["manifest"])
            manifest_path.write_text(
                json.dumps(artifacts["manifest"], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            saved_paths.append(manifest_path)

            bundle_script_path = save_path.with_name(artifacts["manifest"]["bundle_script"])
            bundle_script_path.write_text(artifacts["bundle_script"], encoding="utf-8")
            saved_paths.append(bundle_script_path)

        for legacy_name in ("data.json", "v1.html", "bundle.json"):
            legacy_path = save_path.with_name(f"{save_path.stem}.{legacy_name}")
            if legacy_path.exists():
                legacy_path.unlink()
                removed_paths.append(legacy_path)

    return saved_paths, removed_paths


def _open_in_browser(save_path: Path, translations: dict) -> None:
    """Open the report file in the default browser."""
    import webbrowser

    url = save_path.as_uri() if hasattr(save_path, "as_uri") else f"file://{save_path}"
    webbrowser.open(url)
    print(translations.get("opening_browser", "Opening in browser..."))


def maybe_open_browser(save_path: Path, translations: dict, *, explicit_open: bool | None) -> None:
    """Decide whether to open the report in the browser.

    Decision logic:
      --open      → open immediately, no prompt
      --no-open   → skip entirely
      (neither)   → prompt if interactive TTY; skip if non-interactive
    """
    if explicit_open is True:
        _open_in_browser(save_path, translations)
        return
    if explicit_open is False:
        return
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return
    try:
        prompt = translations.get("open_browser_prompt", "Open in browser? [Y/n]: ")
        response = input("\n" + prompt).strip().lower()
        if response in ("", "y", "yes"):
            _open_in_browser(save_path, translations)
    except (EOFError, KeyboardInterrupt):
        return


def print_save_summary(translations: dict, save_path: Path, saved_paths: list[Path], removed_paths: list[Path]) -> None:
    """Print a summary of all saved and cleaned-up file paths."""
    print(translations.get("report_saved", "Report saved: {path}").format(path=save_path))
    for path in saved_paths[1:]:
        print(f"Report data saved: {path}")
    for path in removed_paths:
        print(f"Removed legacy report artifact: {path}")


def main() -> None:
    """CLI entrypoint: parse args, scan project, render and optionally save report."""
    parser = build_argument_parser()
    args = parser.parse_args()
    normalize_args(args, parser)

    lang = args.lang or get_language()
    translations = load_i18n(lang)
    project_path = Path(args.path).resolve()
    save_path = resolve_save_path(args)

    validate_input_path(project_path, translations)
    project = load_project(project_path, translations)
    output, artifacts = render_output(args, project, lang, save_path)

    if save_path:
        try:
            saved_paths, removed_paths = write_report_files(save_path, output, artifacts, args.asset_mode)
        except Exception as error:
            message = translations.get("error_save_failed", "Error: Could not save file: {error}")
            print(message.format(error=error), file=sys.stderr)
            raise SystemExit(1) from error

        print_save_summary(translations, save_path, saved_paths, removed_paths)
        maybe_open_browser(save_path, translations, explicit_open=args.explicit_open)
        return

    if args.format == "html":
        print("HTML report generated. Use --save or --save-dir to persist the output.")
        print(translations.get("help_save_example", "Example: python %(prog)s --save report.html"))
        return

    print(output)


if __name__ == "__main__":
    main()
