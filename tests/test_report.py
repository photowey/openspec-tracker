"""Unit tests for report.py rendering helpers."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from parser import Change, OpenSpecProject, Task, TaskStatus, compute_change_metrics
from report import render_ascii_table, render_bundle_script, render_html_report


def make_change(name: str, statuses: list[TaskStatus]) -> Change:
    tasks = [
        Task(number=str(index + 1), description=f"task-{index + 1}", status=status)
        for index, status in enumerate(statuses)
    ]
    change = Change(
        name=name,
        proposal_path=Path(f"/tmp/{name}/proposal.md"),
        tasks_path=None,
        design_path=None,
        tasks=tasks,
    )
    compute_change_metrics(change)
    return change


def make_project() -> OpenSpecProject:
    root = Path("/tmp/openspec-tracker-report-tests")
    return OpenSpecProject(
        root_path=root,
        changes_dir=root / "openspec" / "changes",
        archive_dir=root / "openspec" / "changes" / "archive",
        specs_dir=root / "openspec" / "specs",
    )


def test_render_ascii_table_uses_total_tasks_label():
    project = make_project()
    project.changes.append(make_change("2026-03-10-add-payments", [TaskStatus.COMPLETED, TaskStatus.NOT_STARTED]))

    report = render_ascii_table(project, "en")

    assert "Total Tasks:     2" in report
    assert "Tasks Total Changes" not in report


def test_render_bundle_script_escapes_script_breakout_sequences():
    script = render_bundle_script({
        "danger": "</script><script>alert(1)</script>",
    })

    assert "\\u003c/script\\u003e\\u003cscript\\u003ealert(1)\\u003c/script\\u003e" in script
    assert "</script><script>alert(1)</script>" not in script


def test_render_html_report_escapes_embedded_bootstrap_and_bundle_data():
    project = make_project()
    project_name = 'demo </script><script>alert("boot")</script>'
    generated_at = "2026-03-12T00:00:00"
    manifest = {
        "schema_version": "2",
        "build_id": "abc123def456",
        "asset_mode": "single-file",
        "generated_at": generated_at,
        "project_name": project_name,
        "project_path": str(project.root_path),
    }
    summary = {
        "total_changes": 0,
        "completed_changes": 0,
        "in_progress_changes": 0,
        "not_started_changes": 0,
        "active_count": 0,
        "archived_count": 0,
        "total_tasks": 0,
        "completed_tasks": 0,
        "overall_percentage": 0,
        "changes_progress": 0,
        "spec_count": 0,
        "rules_count": 0,
    }
    spec_summary = {
        "total_count": 0,
        "active_count": 0,
        "archived_count": 0,
        "completed_count": 0,
        "unlinked_count": 0,
    }
    summary_data = {
        "project_name": project_name,
        "project_path": str(project.root_path),
        "generated_at": generated_at,
        "summary": summary,
        "spec_summary": spec_summary,
        "config": {
            "schema": "spec-driven",
            "path": str(project.root_path / "openspec" / "config.yaml"),
        },
        "schema_version": "2",
        "build_id": manifest["build_id"],
        "manifest": manifest,
    }
    bundle = {
        "project_name": project_name,
        "project_path": str(project.root_path),
        "generated_at": generated_at,
        "summary": summary,
        "spec_summary": spec_summary,
        "config": summary_data["config"],
        "active_changes": [],
        "archived_changes": [],
        "specs": [],
    }

    html = render_html_report(
        project,
        "en",
        report_assets={
            "bundle": bundle,
            "summary": summary_data,
            "manifest": manifest,
            "bundle_script": render_bundle_script(bundle),
        },
        asset_mode="single-file",
    )

    assert '</script><script>alert("boot")</script>' not in html
    assert "\\u003c/script\\u003e\\u003cscript\\u003ealert(\\\"boot\\\")\\u003c/script\\u003e" in html
