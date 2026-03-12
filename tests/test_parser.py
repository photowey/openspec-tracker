"""Unit tests for parser.py core logic."""
from __future__ import annotations

import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from parser import (
    Change,
    Task,
    TaskStatus,
    compute_change_metrics,
    count_rules,
    parse_simple_yaml,
    parse_tasks_content,
)


class TestParseTasksContent:
    def test_basic_checkboxes(self):
        content = textwrap.dedent("""\
            ## Tasks
            - [x] 1.1 Build API
            - [ ] 1.2 Ship UI
        """)
        tasks = parse_tasks_content(content)
        assert len(tasks) == 2
        assert tasks[0].status == TaskStatus.COMPLETED
        assert tasks[0].number == "1.1"
        assert tasks[0].description == "Build API"
        assert tasks[0].section == "Tasks"
        assert tasks[1].status == TaskStatus.NOT_STARTED
        assert tasks[1].number == "1.2"
        assert tasks[1].description == "Ship UI"

    def test_asterisk_markers(self):
        content = "* [x] Done\n* [ ] Todo\n"
        tasks = parse_tasks_content(content)
        assert len(tasks) == 2
        assert tasks[0].status == TaskStatus.COMPLETED
        assert tasks[1].status == TaskStatus.NOT_STARTED

    def test_legacy_html_checked(self):
        content = '- <input type="checkbox" checked> Legacy done\n'
        tasks = parse_tasks_content(content)
        assert len(tasks) == 1
        assert tasks[0].status == TaskStatus.COMPLETED
        assert tasks[0].description == "Legacy done"

    def test_legacy_html_unchecked(self):
        content = '- <input type="checkbox"> Legacy todo\n'
        tasks = parse_tasks_content(content)
        assert len(tasks) == 1
        assert tasks[0].status == TaskStatus.NOT_STARTED
        assert tasks[0].description == "Legacy todo"

    def test_multilevel_numbering(self):
        content = "- [x] 1 Top level\n- [ ] 1.1 Second level\n- [ ] 1.1.1 Third level\n"
        tasks = parse_tasks_content(content)
        assert tasks[0].number == "1"
        assert tasks[0].description == "Top level"
        assert tasks[1].number == "1.1"
        assert tasks[1].description == "Second level"
        assert tasks[2].number == "1.1.1"
        assert tasks[2].description == "Third level"

    def test_no_number(self):
        content = "- [ ] Just a task without number\n"
        tasks = parse_tasks_content(content)
        assert tasks[0].number == ""
        assert tasks[0].description == "Just a task without number"

    def test_section_grouping(self):
        content = textwrap.dedent("""\
            ## Backend
            - [x] API endpoint
            ### Frontend
            - [ ] UI component
        """)
        tasks = parse_tasks_content(content)
        assert len(tasks) == 2
        assert tasks[0].section == "Backend"
        assert tasks[1].section == "Frontend"

    def test_description_containing_brackets(self):
        """Ensure [x] inside description is not mangled."""
        content = "- [x] Update [x] flag handling\n"
        tasks = parse_tasks_content(content)
        assert tasks[0].status == TaskStatus.COMPLETED
        assert "[x]" in tasks[0].description

    def test_empty_content(self):
        assert parse_tasks_content("") == []

    def test_no_checkboxes(self):
        content = "## Header\nSome text\n- plain list item\n"
        assert parse_tasks_content(content) == []

    def test_indented_checkboxes(self):
        content = "  - [x] Indented task\n    - [ ] Deeper indent\n"
        tasks = parse_tasks_content(content)
        assert len(tasks) == 2

    def test_case_insensitive_checkbox(self):
        content = "- [X] Uppercase X\n"
        tasks = parse_tasks_content(content)
        assert len(tasks) == 1
        assert tasks[0].status == TaskStatus.COMPLETED


class TestComputeChangeMetrics:
    def _make_change(self, statuses: list[TaskStatus]) -> Change:
        tasks = [Task(number=str(i), description=f"t{i}", status=s) for i, s in enumerate(statuses)]
        return Change(
            name="test",
            proposal_path=Path("proposal.md"),
            tasks_path=None,
            design_path=None,
            tasks=tasks,
        )

    def test_all_completed(self):
        c = self._make_change([TaskStatus.COMPLETED, TaskStatus.COMPLETED])
        compute_change_metrics(c)
        assert c.status == TaskStatus.COMPLETED
        assert c.completion_percentage == 100
        assert c.completed_count == 2

    def test_partial(self):
        c = self._make_change([TaskStatus.COMPLETED, TaskStatus.NOT_STARTED])
        compute_change_metrics(c)
        assert c.status == TaskStatus.IN_PROGRESS
        assert c.completion_percentage == 50
        assert c.completed_count == 1

    def test_none_started(self):
        c = self._make_change([TaskStatus.NOT_STARTED, TaskStatus.NOT_STARTED])
        compute_change_metrics(c)
        assert c.status == TaskStatus.NOT_STARTED
        assert c.completion_percentage == 0
        assert c.completed_count == 0

    def test_empty_tasks(self):
        c = self._make_change([])
        compute_change_metrics(c)
        assert c.status == TaskStatus.NOT_STARTED
        assert c.completion_percentage == 0
        assert c.completed_count == 0


class TestCountRules:
    def test_dict_rules(self):
        config = {"rules": {"group1": {"r1": True, "r2": True}, "group2": ["a", "b"]}}
        assert count_rules(config) == 4

    def test_list_rules(self):
        assert count_rules({"rules": [1, 2, 3]}) == 3

    def test_empty(self):
        assert count_rules({}) == 0
        assert count_rules({"rules": {}}) == 0

    def test_scalar_rule(self):
        assert count_rules({"rules": "single"}) == 1


class TestParseSimpleYaml:
    def test_flat_key_value(self):
        result = parse_simple_yaml("schema: spec-driven\nversion: 2\n")
        assert result == {"schema": "spec-driven", "version": 2}

    def test_nested_dict(self):
        text = textwrap.dedent("""\
            rules:
              naming:
                camelCase: true
                snake_case: false
        """)
        result = parse_simple_yaml(text)
        assert result["rules"]["naming"]["camelCase"] is True
        assert result["rules"]["naming"]["snake_case"] is False

    def test_nested_list(self):
        text = textwrap.dedent("""\
            rules:
              formats:
                - json
                - yaml
        """)
        result = parse_simple_yaml(text)
        assert result["rules"]["formats"] == ["json", "yaml"]

    def test_mixed_structure(self):
        text = textwrap.dedent("""\
            schema: spec-driven
            rules:
              naming:
                rule1: true
                rule2: true
              formats:
                - json
                - yaml
        """)
        result = parse_simple_yaml(text)
        assert result["schema"] == "spec-driven"
        assert count_rules(result) == 4

    def test_comments_and_blank_lines(self):
        text = "# comment\nkey: value\n\n# another\nfoo: bar\n"
        result = parse_simple_yaml(text)
        assert result == {"key": "value", "foo": "bar"}

    def test_quoted_values(self):
        text = 'name: "hello world"\nalt: \'single\'\n'
        result = parse_simple_yaml(text)
        assert result["name"] == "hello world"
        assert result["alt"] == "single"

    def test_null_and_booleans(self):
        text = "a: null\nb: true\nc: false\nd: ~\n"
        result = parse_simple_yaml(text)
        assert result["a"] is None
        assert result["b"] is True
        assert result["c"] is False
        assert result["d"] is None

    def test_empty_input(self):
        assert parse_simple_yaml("") == {}
        assert parse_simple_yaml("# only comments\n") == {}


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
