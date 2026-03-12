"""
OpenSpec project parsing helpers.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

_CHECKBOX_PATTERN = re.compile(
    r"^\s*[-*]\s*(\[x\]|\[\s*\]|<input\s+[^>]*>)",
    re.IGNORECASE,
)
_SECTION_HEADING_PATTERN = re.compile(r"^#{2,3}\s+(.+)$")
_TASK_NUMBER_PATTERN = re.compile(r"^(\d+(?:\.\d+)*)\s")
_HTML_TAG_PREFIX_PATTERN = re.compile(r"^<[^>]+>\s*")


class TaskStatus(Enum):
    COMPLETED = "completed"
    IN_PROGRESS = "in_progress"
    NOT_STARTED = "not_started"


@dataclass
class Task:
    number: str
    description: str
    status: TaskStatus
    section: str = ""


@dataclass
class Change:
    name: str
    proposal_path: Path
    tasks_path: Optional[Path]
    design_path: Optional[Path]
    tasks: list[Task] = field(default_factory=list)
    completed_count: int = 0
    status: TaskStatus = TaskStatus.NOT_STARTED
    completion_percentage: int = 0


@dataclass
class OpenSpecProject:
    root_path: Path
    changes_dir: Path
    archive_dir: Path
    changes: list[Change] = field(default_factory=list)
    archived_changes: list[Change] = field(default_factory=list)
    specs_dir: Path = field(default_factory=Path)
    rules_count: int = 0
    config: dict = field(default_factory=dict)


def parse_tasks_file(path: Path) -> list[Task]:
    """Parse task items from a Markdown tasks file."""
    if not path.exists():
        return []
    content = path.read_text(encoding="utf-8")
    return parse_tasks_content(content)


def parse_tasks_content(content: str) -> list[Task]:
    """Parse task items from raw Markdown content (testable without filesystem)."""
    tasks: list[Task] = []
    current_section = ""
    for line in content.split("\n"):
        heading_match = _SECTION_HEADING_PATTERN.match(line.strip())
        if heading_match:
            current_section = heading_match.group(1).strip()
            continue
        match = _CHECKBOX_PATTERN.match(line)
        if not match:
            continue
        marker = match.group(1)
        is_checked = marker.lower().startswith("[x") or "checked" in marker.lower()

        task_text = line[match.end():].strip()
        task_text = _HTML_TAG_PREFIX_PATTERN.sub("", task_text).strip()

        number_match = _TASK_NUMBER_PATTERN.match(task_text)
        number = ""
        if number_match:
            number = number_match.group(1)
            task_text = task_text[number_match.end():].strip()

        status = TaskStatus.COMPLETED if is_checked else TaskStatus.NOT_STARTED
        tasks.append(Task(number=number, description=task_text, status=status, section=current_section))
    return tasks


def compute_change_metrics(change: Change) -> None:
    """Compute completion stats for a change based on its tasks list."""
    if not change.tasks:
        change.completed_count = 0
        change.completion_percentage = 0
        change.status = TaskStatus.NOT_STARTED
        return
    completed = sum(1 for t in change.tasks if t.status == TaskStatus.COMPLETED)
    total = len(change.tasks)
    change.completed_count = completed
    change.completion_percentage = int((completed / total) * 100) if total > 0 else 0
    change.status = _determine_change_status(change.tasks, completed)


def _determine_change_status(tasks: list[Task], completed: int) -> TaskStatus:
    if completed == len(tasks):
        return TaskStatus.COMPLETED
    if completed > 0:
        return TaskStatus.IN_PROGRESS
    return TaskStatus.NOT_STARTED


def count_rules(config: dict) -> int:
    rules = config.get("rules", {})
    if isinstance(rules, dict):
        total = 0
        for rule_group in rules.values():
            if isinstance(rule_group, (dict, list, tuple, set)):
                total += len(rule_group)
            elif rule_group:
                total += 1
        return total
    if isinstance(rules, (list, tuple, set)):
        return len(rules)
    return 1 if rules else 0


def parse_change_directory(path: Path) -> Optional[Change]:
    """Parse a single change directory and return a Change instance."""
    proposal_path = path / "proposal.md"
    if not proposal_path.exists():
        return None
    tasks_path = path / "tasks.md"
    design_path = path / "design.md"
    change = Change(
        name=path.name,
        proposal_path=proposal_path,
        tasks_path=tasks_path if tasks_path.exists() else None,
        design_path=design_path if design_path.exists() else None,
    )
    if change.tasks_path:
        change.tasks = parse_tasks_file(change.tasks_path)
        compute_change_metrics(change)
    return change


def _iter_visible_dirs(directory: Path):
    """Yield visible (non-dot) subdirectories sorted by name."""
    if not directory.exists():
        return
    for item in sorted(directory.iterdir(), key=lambda p: p.name):
        if item.is_dir() and not item.name.startswith("."):
            yield item


def scan_openspec_project(path: Path) -> Optional[OpenSpecProject]:
    """Scan an OpenSpec project and return the parsed project model."""
    openspec_dir = path / "openspec"
    if not openspec_dir.exists() or not openspec_dir.is_dir():
        return None
    changes_dir = openspec_dir / "changes"
    archive_dir = changes_dir / "archive"
    specs_dir = openspec_dir / "specs"
    project = OpenSpecProject(
        root_path=path,
        changes_dir=changes_dir,
        archive_dir=archive_dir,
        specs_dir=specs_dir,
    )
    for item in _iter_visible_dirs(changes_dir):
        if item.name == "archive":
            continue
        change = parse_change_directory(item)
        if change:
            project.changes.append(change)
    for item in _iter_visible_dirs(archive_dir):
        change = parse_change_directory(item)
        if change:
            project.archived_changes.append(change)
    config_path = openspec_dir / "config.yaml"
    if config_path.exists():
        try:
            project.config = parse_simple_yaml(config_path.read_text(encoding="utf-8"))
            project.rules_count = count_rules(project.config)
        except Exception:
            pass
    return project


def parse_simple_yaml(text: str) -> dict:
    """Minimal YAML parser for flat/one-level-nested config files.

    Handles the subset used by openspec config.yaml:
      key: value
      parent:
        child_key: child_value
        list_parent:
          - item
    Does NOT handle multi-line values, anchors, flow syntax, etc.
    """
    root: dict = {}
    # stack entries: (indent, container, parent_dict, parent_key)
    stack: list[tuple[int, dict | list, dict | None, str | None]] = [(-1, root, None, None)]

    for raw_line in text.splitlines():
        stripped = raw_line.rstrip()
        if not stripped or stripped.lstrip().startswith("#"):
            continue
        indent = len(stripped) - len(stripped.lstrip())
        content = stripped.lstrip()

        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        current = stack[-1][1]
        parent_dict = stack[-1][2]
        parent_key = stack[-1][3]

        if content.startswith("- "):
            item_value = _yaml_scalar(content[2:].strip())
            if isinstance(current, list):
                current.append(item_value)
            elif isinstance(current, dict) and len(current) == 0 and parent_dict is not None and parent_key is not None:
                new_list: list = [item_value]
                parent_dict[parent_key] = new_list
                stack[-1] = (stack[-1][0], new_list, parent_dict, parent_key)
            continue

        if ":" not in content:
            continue
        if not isinstance(current, dict):
            continue
        key, _, rest = content.partition(":")
        key = key.strip()
        value = rest.strip()

        if value:
            current[key] = _yaml_scalar(value)
        else:
            current[key] = {}
            stack.append((indent, current[key], current, key))

    return root


def _yaml_scalar(value: str):
    """Convert a YAML scalar string to a Python value."""
    if value in ("true", "True", "yes", "on"):
        return True
    if value in ("false", "False", "no", "off"):
        return False
    if value in ("null", "~", ""):
        return None
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        pass
    for quote in ('"', "'"):
        if value.startswith(quote) and value.endswith(quote) and len(value) >= 2:
            return value[1:-1]
    return value


def _last_key_of(d: dict) -> str | None:
    """Return the last key inserted into a dict (Python 3.7+ insertion order)."""
    key = None
    for key in d:
        pass
    return key
