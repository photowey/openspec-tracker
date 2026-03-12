"""
OpenSpec report data builders and renderers.
"""
import json
import re
from hashlib import sha256
from datetime import datetime
from pathlib import Path

from parser import OpenSpecProject, TaskStatus
from utils import (
    format_status_indicator,
    get_available_languages,
    get_language_options,
    load_html_template,
    load_i18n,
    load_report_app_script,
    load_report_styles,
)


REPORT_SCHEMA_VERSION = "2"
CHANGE_NAME_DATE_PATTERN = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[-_].*)?$")
SPEC_TITLE_PATTERN = re.compile(r"^#\s+(.*)$")
SPEC_HEADING_PATTERN = re.compile(r"^(#{2,6})\s+(.+)$")
SPEC_REQUIREMENT_PATTERN = re.compile(r"^###\s+(Requirement:\s+.+|FR-\d+:\s+.+)$")
SPEC_SCENARIO_PATTERN = re.compile(r"^####\s+Scenario:\s+(.+)$")
SPEC_LINK_PATTERN_TEMPLATE = r"(?<![A-Za-z0-9])`?{slug}`?(?![A-Za-z0-9])"
# Phrases that negate a spec reference (Chinese + English) so that lines like
# "billing: unchanged" are not treated as linking a change to the billing spec.
SPEC_NEGATIVE_REFERENCE_MARKERS = (
    "\u65e0\u9700\u4fee\u6539",   # "no modification needed" (zh)
    "\u4e0d\u53d8",               # "unchanged" (zh)
    "unchanged",
    "no change",
    "no changes",
    "without change",
)


def get_existing_change_files(change) -> list:
    """Return the list of existing file paths (proposal, tasks, design) for a change."""
    return [
        file_path
        for file_path in [change.proposal_path, change.tasks_path, change.design_path]
        if file_path and file_path.exists()
    ]


def parse_change_name_date(change_name: str):
    """Extract a date from a change directory name like '2026-03-01-add-payments'."""
    match = CHANGE_NAME_DATE_PATTERN.match(change_name)
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y-%m-%d")
    except ValueError:
        return None


def get_change_last_updated(change):
    """Return the most recent modification time across a change's files."""
    file_paths = get_existing_change_files(change)
    if not file_paths:
        return None
    latest_path = max(file_paths, key=lambda file_path: file_path.stat().st_mtime)
    return datetime.fromtimestamp(latest_path.stat().st_mtime)


def build_task_sections(change) -> list:
    """Group tasks by section heading and compute per-section completion counts."""
    sections = {}
    for task in change.tasks:
        section_name = task.section or ""
        if section_name not in sections:
            sections[section_name] = {
                "name": section_name,
                "task_count": 0,
                "completed_task_count": 0,
                "tasks": [],
            }
        section = sections[section_name]
        section["task_count"] += 1
        if task.status == TaskStatus.COMPLETED:
            section["completed_task_count"] += 1
        section["tasks"].append(serialize_task(task))
    return list(sections.values())


def build_timeline_metadata(change) -> dict:
    """Build sort/display date info for a change, preferring name-embedded dates."""
    name_date = parse_change_name_date(change.name)
    updated_at = get_change_last_updated(change)
    if name_date:
        return {
            "sort_at": name_date.isoformat(),
            "display_at": name_date.strftime("%Y-%m-%d"),
            "source": "name",
            "updated_at": updated_at.isoformat() if updated_at else "",
        }
    if updated_at:
        return {
            "sort_at": updated_at.isoformat(),
            "display_at": updated_at.strftime("%Y-%m-%d %H:%M"),
            "source": "filesystem",
            "updated_at": updated_at.isoformat(),
        }
    return {
        "sort_at": "",
        "display_at": "",
        "source": "unknown",
        "updated_at": "",
    }


def strip_markdown_text(value: str) -> str:
    """Remove inline Markdown formatting (backticks, bold, list markers)."""
    cleaned = re.sub(r"`([^`]+)`", r"\1", value)
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"^\s*[-*]\s*", "", cleaned)
    return cleaned.strip()


def humanize_slug(slug: str) -> str:
    return slug.replace("_", " ").replace("-", " ").strip().title()


def collect_markdown_sections(content: str) -> list:
    """Split Markdown content into sections keyed by heading level and title."""
    sections = []
    current = None
    for line in content.splitlines():
        heading_match = SPEC_HEADING_PATTERN.match(line.strip())
        if heading_match:
            if current:
                sections.append(current)
            current = {
                "level": len(heading_match.group(1)),
                "title": heading_match.group(2).strip(),
                "lines": [],
            }
            continue
        if current:
            current["lines"].append(line.rstrip())
    if current:
        sections.append(current)
    return sections


def find_first_section(sections: list, titles: tuple[str, ...]):
    for section in sections:
        if section["title"].strip().lower() in titles:
            return section
    return None


def extract_first_paragraph(lines: list) -> str:
    """Extract the first non-empty, non-heading paragraph from a list of lines."""
    paragraph = []
    in_code_block = False
    for raw_line in lines:
        line = raw_line.strip()
        if line.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        if not line:
            if paragraph:
                break
            continue
        if line.startswith("#"):
            continue
        paragraph.append(strip_markdown_text(line))
    return " ".join(part for part in paragraph if part).strip()


def infer_spec_status(content: str, sections: list) -> str:
    status_section = find_first_section(sections, ("status",))
    if status_section:
        for line in status_section["lines"]:
            cleaned = strip_markdown_text(line)
            if cleaned:
                return cleaned
    if "## ADDED Requirements" in content:
        return "ADDED"
    return "Documented"


def infer_spec_summary(content: str, sections: list) -> str:
    for section_name in ("description", "summary"):
        section = find_first_section(sections, (section_name,))
        if section:
            paragraph = extract_first_paragraph(section["lines"])
            if paragraph:
                return paragraph
    title_match = SPEC_TITLE_PATTERN.search(content)
    title_line = title_match.group(1).strip() if title_match else ""
    fallback_lines = [
        line for line in content.splitlines()
        if line.strip() and line.strip() != title_line and not line.strip().startswith("#")
    ]
    return extract_first_paragraph(fallback_lines)


def collect_related_specs(section) -> list:
    if not section:
        return []
    related = []
    for line in section["lines"]:
        related.extend(re.findall(r"`([^`]+)`", line))
    return related


def summarize_status_label(status_text: str) -> str:
    normalized = status_text.strip().lower()
    if "ready" in normalized:
        return "ready"
    if "accept" in normalized or "defer" in normalized:
        return "accepted"
    if "draft" in normalized:
        return "draft"
    if "added" in normalized:
        return "added"
    return "documented"


def parse_spec_file(spec_dir: Path) -> dict | None:
    """Parse a spec.md file and return structured metadata (title, requirements, etc.)."""
    spec_file = spec_dir / "spec.md"
    if not spec_file.exists():
        return None
    content = spec_file.read_text(encoding="utf-8")
    sections = collect_markdown_sections(content)
    title_match = SPEC_TITLE_PATTERN.search(content)
    raw_title = title_match.group(1).strip() if title_match else humanize_slug(spec_dir.name)
    title = raw_title.replace("Spec:", "").strip()
    requirement_titles = [
        strip_markdown_text(match.group(1))
        for match in (SPEC_REQUIREMENT_PATTERN.match(line.strip()) for line in content.splitlines())
        if match
    ]
    scenario_titles = [
        strip_markdown_text(match.group(1))
        for match in (SPEC_SCENARIO_PATTERN.match(line.strip()) for line in content.splitlines())
        if match
    ]
    related_specs = collect_related_specs(find_first_section(sections, ("related specs",)))
    status_text = infer_spec_status(content, sections)
    updated_at = datetime.fromtimestamp(spec_file.stat().st_mtime)
    return {
        "id": spec_dir.name,
        "title": title,
        "status_text": status_text,
        "status_kind": summarize_status_label(status_text),
        "summary": infer_spec_summary(content, sections),
        "requirement_count": len(requirement_titles),
        "scenario_count": len(scenario_titles),
        "requirement_titles": requirement_titles,
        "scenario_titles": scenario_titles,
        "related_specs": related_specs,
        "path": str(spec_file),
        "updated_at": updated_at.isoformat(),
        "updated_display": updated_at.strftime("%Y-%m-%d %H:%M"),
    }


def list_visible_directories(path: Path) -> list[Path]:
    if not path.exists():
        return []
    return sorted(
        (
            item
            for item in path.iterdir()
            if item.is_dir() and not item.name.startswith(".")
        ),
        key=lambda item: item.name,
    )


def get_change_spec_directories(change) -> list[Path]:
    return list_visible_directories(change.proposal_path.parent / "specs")


def collect_change_spec_dirs(change) -> set[str]:
    return {item.name for item in get_change_spec_directories(change)}


def collect_change_search_text(change) -> str:
    contents = []
    for file_path in get_existing_change_files(change):
        try:
            contents.append(file_path.read_text(encoding="utf-8"))
        except OSError:
            continue
    return "\n".join(contents)


def build_related_change_payload(serialized_change: dict) -> dict:
    return {
        "change_key": serialized_change["change_key"],
        "name": serialized_change["name"],
        "kind": serialized_change["kind"],
        "status": serialized_change["status"],
        "completion_percentage": serialized_change["completion_percentage"],
        "task_count": serialized_change["task_count"],
        "completed_task_count": serialized_change["completed_task_count"],
        "timeline": serialized_change["timeline"],
    }


def build_change_record(change, kind: str) -> dict:
    serialized_change = serialize_change(change, kind)
    return {
        "raw": change,
        "data": serialized_change,
        "local_specs": collect_change_spec_dirs(change),
        "search_text": collect_change_search_text(change),
    }


def build_spec_entry(
    spec_dir: Path,
    source_kind: str,
    owner_change_key: str = "",
    owner_change_name: str = "",
) -> dict:
    spec_file = spec_dir / "spec.md"
    return {
        "id": spec_dir.name,
        "path": spec_dir,
        "source_kind": source_kind,
        "owner_change_key": owner_change_key,
        "owner_change_name": owner_change_name,
        "mtime": spec_file.stat().st_mtime if spec_file.exists() else 0,
    }


def choose_preferred_spec_entry(existing: dict | None, candidate: dict) -> dict:
    if not existing:
        return candidate
    source_priority = {"archive": 0, "change": 1}
    existing_key = (
        source_priority.get(existing["source_kind"], 0),
        existing["mtime"],
        existing["owner_change_key"],
        str(existing["path"]),
    )
    candidate_key = (
        source_priority.get(candidate["source_kind"], 0),
        candidate["mtime"],
        candidate["owner_change_key"],
        str(candidate["path"]),
    )
    return candidate if candidate_key > existing_key else existing


def collect_project_spec_entries(project: OpenSpecProject) -> list[dict]:
    """Collect all spec directory entries from changes and the global specs dir, deduplicating by id."""
    entries_by_id: dict[str, dict] = {}

    for change in sorted(project.changes, key=lambda item: item.name):
        owner_change_key = f"active:{change.name}"
        for spec_dir in get_change_spec_directories(change):
            entry = build_spec_entry(
                spec_dir,
                "change",
                owner_change_key=owner_change_key,
                owner_change_name=change.name,
            )
            entries_by_id[entry["id"]] = choose_preferred_spec_entry(
                entries_by_id.get(entry["id"]),
                entry,
            )

    for spec_dir in list_visible_directories(project.specs_dir):
        entry = build_spec_entry(spec_dir, "archive")
        entries_by_id[entry["id"]] = choose_preferred_spec_entry(
            entries_by_id.get(entry["id"]),
            entry,
        )

    return sorted(
        entries_by_id.values(),
        key=lambda item: (item["source_kind"] != "change", item["id"]),
    )


def change_mentions_spec(search_text: str, spec_id: str) -> bool:
    """Check if search_text references spec_id positively (ignoring negation phrases)."""
    if not search_text:
        return False
    pattern = re.compile(SPEC_LINK_PATTERN_TEMPLATE.format(slug=re.escape(spec_id)), re.IGNORECASE)
    for line in search_text.splitlines():
        lowered = line.lower()
        if not pattern.search(line):
            continue
        if any(marker in lowered for marker in SPEC_NEGATIVE_REFERENCE_MARKERS):
            continue
        return True
    return False


def sort_related_changes(related_changes: list) -> list:
    return sorted(
        related_changes,
        key=lambda change: (
            change["timeline"]["sort_at"] != "",
            change["timeline"]["sort_at"],
            change["name"],
        ),
        reverse=True,
    )


def build_related_changes(spec_entry: dict, change_records: list) -> list:
    related_by_key = {}
    owner_change_key = spec_entry.get("owner_change_key", "")

    for change_record in change_records:
        serialized_change = change_record["data"]
        change_key = serialized_change["change_key"]
        if (
            change_key == owner_change_key
            or spec_entry["id"] in change_record["local_specs"]
            or change_mentions_spec(change_record["search_text"], spec_entry["id"])
        ):
            related_by_key[change_key] = build_related_change_payload(serialized_change)

    return sort_related_changes(list(related_by_key.values()))


def select_primary_related_change(spec_entry: dict, related_changes: list):
    owner_change_key = spec_entry.get("owner_change_key", "")
    if owner_change_key:
        for change in related_changes:
            if change["change_key"] == owner_change_key:
                return change
    return related_changes[0] if related_changes else None


def map_change_status_to_spec_bucket(status: str) -> str:
    if status == TaskStatus.COMPLETED.value:
        return "completed"
    if status == TaskStatus.IN_PROGRESS.value:
        return "active"
    return "unlinked"


def build_spec_implementation(spec_entry: dict, related_changes: list) -> dict:
    if spec_entry["source_kind"] == "archive":
        return {
            "status": "archived",
            "kind": "archived",
            "bucket": "archived",
            "completion_percentage": None,
            "label": "",
            "related_count": len(related_changes),
        }

    primary_change = select_primary_related_change(spec_entry, related_changes)
    if not primary_change:
        return {
            "status": TaskStatus.NOT_STARTED.value,
            "kind": "active",
            "bucket": "unlinked",
            "completion_percentage": 0,
            "label": spec_entry.get("owner_change_name", ""),
            "related_count": len(related_changes),
        }

    return {
        "status": primary_change["status"],
        "kind": primary_change["kind"],
        "bucket": map_change_status_to_spec_bucket(primary_change["status"]),
        "completion_percentage": primary_change["completion_percentage"],
        "label": primary_change["name"],
        "related_count": len(related_changes),
    }


def build_specs_data(project: OpenSpecProject, change_records: list) -> list:
    """Build the full specs data list with related changes and implementation status."""
    specs = []
    spec_entries = collect_project_spec_entries(project)
    if not spec_entries:
        return specs

    for spec_entry in spec_entries:
        spec_data = parse_spec_file(spec_entry["path"])
        if not spec_data:
            continue
        spec_data["source_kind"] = spec_entry["source_kind"]
        related_changes = build_related_changes(spec_entry, change_records)
        spec_data["related_changes"] = related_changes
        spec_data["implementation"] = build_spec_implementation(spec_entry, related_changes)
        specs.append(spec_data)
    return specs


def serialize_task(task) -> dict:
    return {
        "number": task.number,
        "description": task.description,
        "status": task.status.value,
        "section": task.section,
    }


def serialize_change(change, kind: str) -> dict:
    """Convert a Change object to a JSON-serializable dict for report output."""
    return {
        "change_key": f"{kind}:{change.name}",
        "name": change.name,
        "kind": kind,
        "status": change.status.value,
        "completion_percentage": change.completion_percentage,
        "task_count": len(change.tasks),
        "completed_task_count": change.completed_count,
        "tasks": [serialize_task(task) for task in change.tasks],
        "sections": build_task_sections(change),
        "timeline": build_timeline_metadata(change),
        "paths": {
            "proposal": str(change.proposal_path),
            "tasks": str(change.tasks_path) if change.tasks_path else "",
            "design": str(change.design_path) if change.design_path else "",
        },
    }


def build_report_data(project: OpenSpecProject) -> dict:
    """Build the complete report data bundle with summary stats, changes, and specs."""
    change_records = [
        build_change_record(change, "active")
        for change in project.changes
    ] + [
        build_change_record(change, "archived")
        for change in project.archived_changes
    ]
    active_changes = [record["data"] for record in change_records if record["data"]["kind"] == "active"]
    archived_changes = [record["data"] for record in change_records if record["data"]["kind"] == "archived"]
    all_changes = active_changes + archived_changes
    specs = build_specs_data(project, change_records)
    change_lookup = {change["change_key"]: change for change in all_changes}
    for spec in specs:
        for related_change in spec["related_changes"]:
            change = change_lookup.get(related_change["change_key"])
            if not change:
                continue
            change.setdefault("linked_specs", [])
            change["linked_specs"].append({
                "id": spec["id"],
                "title": spec["title"],
                "status_kind": spec["status_kind"],
            })
    for change in all_changes:
        change.setdefault("linked_specs", [])
    completed_changes = sum(1 for change in all_changes if change["status"] == TaskStatus.COMPLETED.value)
    in_progress_changes = sum(1 for change in all_changes if change["status"] == TaskStatus.IN_PROGRESS.value)
    not_started_changes = sum(1 for change in all_changes if change["status"] == TaskStatus.NOT_STARTED.value)
    total_tasks = sum(change["task_count"] for change in all_changes)
    completed_tasks = sum(
        change["completed_task_count"]
        for change in all_changes
    )
    overall_percentage = int(completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
    changes_progress = int(completed_changes / len(all_changes) * 100) if all_changes else 0
    return {
        "project_name": project.root_path.name,
        "project_path": str(project.root_path),
        "generated_at": datetime.now().isoformat(),
        "summary": {
            "total_changes": len(all_changes),
            "completed_changes": completed_changes,
            "in_progress_changes": in_progress_changes,
            "not_started_changes": not_started_changes,
            "active_count": len(active_changes),
            "archived_count": len(archived_changes),
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "overall_percentage": overall_percentage,
            "changes_progress": changes_progress,
            "spec_count": len(specs),
            "rules_count": project.rules_count,
        },
        "spec_summary": {
            "total_count": len(specs),
            "active_count": sum(1 for spec in specs if spec["implementation"]["bucket"] == "active"),
            "archived_count": sum(1 for spec in specs if spec["implementation"]["bucket"] == "archived"),
            "completed_count": sum(1 for spec in specs if spec["implementation"]["bucket"] == "completed"),
            "unlinked_count": sum(1 for spec in specs if spec["implementation"]["bucket"] == "unlinked"),
        },
        "config": {
            "schema": project.config.get("schema", "spec-driven") if project.config else "spec-driven",
            "path": str(project.root_path / "openspec" / "config.yaml"),
        },
        "active_changes": active_changes,
        "archived_changes": archived_changes,
        "specs": specs,
    }


def build_summary_data(report_bundle: dict) -> dict:
    return {
        "project_name": report_bundle["project_name"],
        "project_path": report_bundle["project_path"],
        "generated_at": report_bundle["generated_at"],
        "summary": report_bundle["summary"],
        "spec_summary": report_bundle["spec_summary"],
        "config": report_bundle["config"],
    }


def serialize_json_text(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def serialize_json_for_script(data) -> str:
    """Serialize data for safe embedding inside an HTML <script> block."""
    return (
        json.dumps(data, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def build_file_descriptor(text: str) -> dict:
    data = text.encode("utf-8")
    return {
        "bytes": len(data),
        "sha256": sha256(data).hexdigest(),
    }


def build_report_artifacts(project: OpenSpecProject, base_name: str = "report", asset_mode: str = "split-files") -> dict:
    """Build all report artifacts (data JSONs, CSS, JS, manifest) for HTML output."""
    report_bundle = build_report_data(project)
    build_id = sha256(json.dumps(report_bundle, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    manifest = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "build_id": build_id,
        "asset_mode": asset_mode,
        "generated_at": report_bundle["generated_at"],
        "project_name": report_bundle["project_name"],
        "project_path": report_bundle["project_path"],
    }
    if asset_mode == "split-files":
        manifest.update({
            "summary": f"{base_name}.summary.json",
            "active_changes": f"{base_name}.changes.active.json",
            "archived_changes": f"{base_name}.changes.archived.json",
            "specs": f"{base_name}.specs.json",
            "style": f"{base_name}.css",
            "app_script": f"{base_name}.app.js",
            "bundle_script": f"{base_name}.bundle.js",
            "manifest": f"{base_name}.manifest.json",
        })
    report_styles = load_report_styles()
    report_app_script = load_report_app_script()
    active_changes_data = {
        "build_id": build_id,
        "project_name": report_bundle["project_name"],
        "project_path": report_bundle["project_path"],
        "generated_at": report_bundle["generated_at"],
        "changes": report_bundle["active_changes"],
    }
    archived_changes_data = {
        "build_id": build_id,
        "project_name": report_bundle["project_name"],
        "project_path": report_bundle["project_path"],
        "generated_at": report_bundle["generated_at"],
        "changes": report_bundle["archived_changes"],
    }
    specs_data = {
        "build_id": build_id,
        "project_name": report_bundle["project_name"],
        "project_path": report_bundle["project_path"],
        "generated_at": report_bundle["generated_at"],
        "spec_summary": report_bundle["spec_summary"],
        "specs": report_bundle["specs"],
    }
    bundle_script = render_bundle_script(report_bundle)
    if asset_mode == "split-files":
        manifest["files"] = {
            manifest["active_changes"]: build_file_descriptor(serialize_json_text(active_changes_data)),
            manifest["archived_changes"]: build_file_descriptor(serialize_json_text(archived_changes_data)),
            manifest["specs"]: build_file_descriptor(serialize_json_text(specs_data)),
            manifest["style"]: build_file_descriptor(report_styles),
            manifest["app_script"]: build_file_descriptor(report_app_script),
            manifest["bundle_script"]: build_file_descriptor(bundle_script),
        }
    summary_data = build_summary_data(report_bundle)
    summary_data["schema_version"] = REPORT_SCHEMA_VERSION
    summary_data["build_id"] = build_id
    summary_data["manifest"] = manifest
    return {
        "manifest": manifest,
        "summary": summary_data,
        "active_changes": active_changes_data,
        "archived_changes": archived_changes_data,
        "specs": specs_data,
        "bundle": report_bundle,
        "style": report_styles,
        "app_script": report_app_script,
        "bundle_script": bundle_script,
    }


def render_bundle_script(report_bundle: dict) -> str:
    return "window.reportBundleData = " + serialize_json_for_script(report_bundle) + ";\n"


def render_html_report(
    project: OpenSpecProject,
    lang: str,
    report_assets: dict | None = None,
    asset_mode: str = "split-files",
) -> str:
    """Render the complete HTML report by substituting placeholders in the template."""
    t = load_i18n(lang)
    template = load_html_template()
    artifacts = report_assets or build_report_artifacts(project)
    report_bundle = artifacts["bundle"]
    summary_data = artifacts["summary"]
    manifest = artifacts["manifest"]
    build_id = manifest["build_id"]
    report_styles = load_report_styles()
    report_app_script = load_report_app_script()
    summary = summary_data["summary"]
    timestamp = datetime.fromisoformat(summary_data["generated_at"]).strftime("%Y-%m-%d %H:%M:%S")
    html_lang = "zh-CN" if lang == "zh_CN" else "en"
    circumference = 427.26  # 2 * pi * 68 (SVG circle radius)
    progress_offset = int(circumference * (1 - summary["overall_percentage"] / 100)) if summary["overall_percentage"] > 0 else int(circumference)

    all_i18n = {}
    for lang_code, _ in get_available_languages():
        all_i18n[lang_code] = load_i18n(lang_code)

    report_bootstrap = {
        "i18nData": all_i18n,
        "currentLang": lang,
        "reportBuildId": build_id,
        "reportManifest": manifest,
        "embeddedSummaryData": summary_data,
    }
    if asset_mode == "single-file":
        report_bootstrap["assetMode"] = "single-file"

    replacements = {
        "{html_lang}": html_lang,
        "{title}": t.get("title", "OpenSpec Report"),
        "{timestamp}": timestamp,
        "{generated_time}": t.get("generated_time", "Generated"),
        "{label_project_path}": t.get("project_path", "Project Path"),
        "{project_path}": str(project.root_path),
        "{total_changes}": str(summary["total_changes"]),
        "{label_total_changes}": t.get("total_changes", "Total Changes"),
        "{completed_changes}": str(summary["completed_changes"]),
        "{label_completed}": t.get("completed", "Completed"),
        "{in_progress_changes}": str(summary["in_progress_changes"]),
        "{label_in_progress}": t.get("in_progress", "In Progress"),
        "{not_started_changes}": str(summary["not_started_changes"]),
        "{label_not_started}": t.get("not_started", "Not Started"),
        "{overall_progress}": t.get("overall_progress", "Overall Progress"),
        "{overall_percentage}": str(summary["overall_percentage"]),
        "{progress_offset}": str(progress_offset),
        "{completed_tasks}": str(summary["completed_tasks"]),
        "{total_tasks}": str(summary["total_tasks"]),
        "{tasks_completed}": t.get("tasks_completed", "Tasks Completed"),
        "{changes_progress}": str(summary["changes_progress"]),
        "{changes_completed}": t.get("changes_completed", "Changes Completed"),
        "{tasks_pct}": str(summary["overall_percentage"]),
        "{changes_pct}": str(summary["changes_progress"]),
        "{active_pct}": str(int(summary["active_count"] / summary["total_changes"] * 100) if summary["total_changes"] > 0 else 0),
        "{specs_pct}": str(int(summary["spec_count"] / max(summary["total_changes"], 1) * 100)),
        "{active_changes}": t.get("active_changes", "Active Changes"),
        "{active_count}": str(summary["active_count"]),
        "{archived_changes}": t.get("archived_changes", "Archived Changes"),
        "{archived_count}": str(summary["archived_count"]),
        "{change_status}": t.get("change_status", "Change Status"),
        "{tasks}": t.get("tasks", "Tasks"),
        "{requirements}": t.get("requirements", "Requirements"),
        "{scenarios}": t.get("scenarios", "Scenarios"),
        "{progress}": t.get("progress", "Progress"),
        "{implementation_progress}": t.get("implementation_progress", "Implementation Progress"),
        "{actions}": t.get("actions", "Actions"),
        "{status}": t.get("status", "Status"),
        "{footer}": t.get("footer", "Generated by OpenSpec Tracker"),
        "{btn_copy}": "\U0001f4cb " + t.get("copy_link", "Copy Path"),
        "{btn_copied}": "\u2713 " + t.get("copied", "Copied!"),
        "{btn_details}": t.get("details", "Details"),
        "{view_change}": t.get("view_change", "View Change"),
        "{btn_collapse}": t.get("collapse", "Collapse"),
        "{nav_overview}": t.get("nav_overview", "Overview"),
        "{nav_views}": t.get("nav_views", "Views"),
        "{view_tree}": t.get("view_tree", "Tree View"),
        "{view_timeline}": t.get("view_timeline", "Timeline"),
        "{all_changes}": t.get("all_changes", "All Changes"),
        "{nav_specs}": t.get("nav_specs", "Specifications"),
        "{specs_list}": t.get("specs_list", "Specs"),
        "{label_specs}": t.get("label_specs", "Specs"),
        "{label_rules_count}": t.get("rules_count", "Rules"),
        "{spec_count}": str(summary["spec_count"]),
        "{rules_count}": str(summary["rules_count"]),
        "{spec_description}": t.get("spec_description", "Project specifications"),
        "{spec_filter_all}": t.get("spec_filter_all", "All"),
        "{spec_filter_active}": t.get("spec_filter_active", "Active"),
        "{spec_filter_archived}": t.get("spec_filter_archived", "Archived"),
        "{spec_filter_completed}": t.get("spec_filter_completed", "Completed"),
        "{spec_filter_unlinked}": t.get("spec_filter_unlinked", "Not Started"),
        "{config_info}": t.get("config_info", "Config"),
        "{config_schema}": summary_data["config"]["schema"],
        "{config_path}": summary_data["config"]["path"],
        "{language_options}": get_language_options(lang),
        "{lang_code}": lang,
        "{project_name}": summary_data["project_name"],
        "{report_manifest}": serialize_json_for_script(manifest),
        "{report_build_id}": build_id,
        "{embedded_summary_data}": serialize_json_for_script(summary_data),
        "{report_bootstrap}": serialize_json_for_script(report_bootstrap),
        "{embedded_bundle_script}": artifacts["bundle_script"] if asset_mode == "single-file" else "",
        "{report_style_block}": (
            f'<style>\n{report_styles}\n    </style>'
            if asset_mode == "single-file"
            else f'<link rel="stylesheet" href="{manifest["style"]}?v={build_id}">'
        ),
        "{report_app_block}": (
            f'<script>\n{report_app_script}\n    </script>'
            if asset_mode == "single-file"
            else f'<script src="{manifest["app_script"]}?v={build_id}"></script>'
        ),
        "{i18n_data}": serialize_json_for_script(all_i18n),
    }
    for key, value in replacements.items():
        template = template.replace(key, value)
    return template


def render_ascii_table(project: OpenSpecProject, lang: str) -> str:
    """Render a plain-text ASCII table report for terminal display."""
    t = load_i18n(lang)
    lines = [
        "=" * 80,
        f" {t.get('title', 'OpenSpec Report')} ".center(80),
        f" {t.get('project_path', 'Project Path')}: {project.root_path} ".center(80),
        "=" * 80,
    ]
    all_changes = project.changes + project.archived_changes
    total_changes = len(all_changes)
    completed_changes = sum(1 for c in all_changes if c.status == TaskStatus.COMPLETED)
    in_progress_changes = sum(1 for c in all_changes if c.status == TaskStatus.IN_PROGRESS)
    total_tasks = sum(len(c.tasks) for c in all_changes)
    completed_tasks = sum(c.completed_count for c in all_changes)
    lines.extend([
        f"📊 {t.get('overall_progress', 'Overall Progress')}",
        "-" * 40,
        f"  {t.get('total_changes', 'Total Changes')}:     {total_changes}",
        f"  {t.get('completed', 'Completed')}:       {completed_changes} ({int(completed_changes/total_changes*100) if total_changes > 0 else 0}%)",
        f"  {t.get('in_progress', 'In Progress')}:       {in_progress_changes}",
        f"  {t.get('total_tasks', 'Total Tasks')}:     {total_tasks}",
        f"  {t.get('tasks_completed', 'Tasks Completed')}:     {completed_tasks} ({int(completed_tasks/total_tasks*100) if total_tasks > 0 else 0}%)",
        "",
        f"🔄 {t.get('active_changes', 'Active Changes')}",
        "-" * 80,
        f"{t.get('status', 'Status'):<8} {t.get('progress', 'Progress'):<8} {t.get('change_status', 'Change Status'):<40}",
        "-" * 80,
    ])
    for change in project.changes:
        status_icon = format_status_indicator(change.status)
        progress = f"{change.completion_percentage}%"
        name = change.name[:38] + ".." if len(change.name) > 40 else change.name
        lines.append(f"{status_icon:<8} {progress:<8} {name:<40}")
    if not project.changes:
        lines.append(f"  ({t.get('no_active_changes', 'No active changes')})")
    lines.extend([
        "",
        f"📦 {t.get('archived_changes', 'Archived Changes')}",
        "-" * 80,
    ])
    for change in project.archived_changes:
        status_icon = format_status_indicator(change.status)
        progress = f"{change.completion_percentage}%"
        name = change.name[:38] + ".." if len(change.name) > 40 else change.name
        lines.append(f"{status_icon:<8} {progress:<8} {name:<40}")
    if not project.archived_changes:
        lines.append(f"  ({t.get('no_archived_changes', 'No archived changes')})")
    lines.append("")
    lines.append("=" * 80)
    return "\n".join(lines)


def render_markdown_report(project: OpenSpecProject) -> str:
    """Render a Markdown-formatted project status report."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# OpenSpec Project Status Report",
        f"**Generated**: {timestamp}",
        f"**Project Path**: `{project.root_path}`",
    ]
    all_changes = project.changes + project.archived_changes
    total_changes = len(all_changes)
    completed_changes = sum(1 for c in all_changes if c.status == TaskStatus.COMPLETED)
    in_progress_changes = sum(1 for c in all_changes if c.status == TaskStatus.IN_PROGRESS)
    total_tasks = sum(len(c.tasks) for c in all_changes)
    completed_tasks = sum(c.completed_count for c in all_changes)
    lines.extend([
        "## Summary",
        f"- Total Changes: {total_changes}",
        f"- Completed: {completed_changes} ({int(completed_changes/total_changes*100) if total_changes > 0 else 0}%)",
        f"- In Progress: {in_progress_changes}",
        f"- Total Tasks: {total_tasks}",
        f"- Completed Tasks: {completed_tasks} ({int(completed_tasks/total_tasks*100) if total_tasks > 0 else 0}%)",
        "",
    ])
    if project.changes:
        lines.append("## Active Changes")
        for change in project.changes:
            lines.append(f"### {change.name}")
            lines.append(f"- Progress: {change.completion_percentage}%")
            for task in change.tasks:
                status = "✓" if task.status == TaskStatus.COMPLETED else "○"
                lines.append(f"- {status} {task.number} {task.description}")
    if project.archived_changes:
        lines.append("## Archived Changes")
        for change in project.archived_changes:
            lines.append(f"- {change.name}: {change.completion_percentage}%")
    return "\n".join(lines)


def render_json_output(project: OpenSpecProject) -> str:
    """Render the full report data as formatted JSON."""
    return json.dumps(build_report_data(project), ensure_ascii=False, indent=2)
