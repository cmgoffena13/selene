import datetime
import os
import time
from pathlib import Path

import pytest

from src.core.agents.prompt_utils import (
    TRAINING_DATA_CUTOFF_DATE,
    inject_system_prompt_placeholders,
)

UTC_INSTANT = datetime.datetime(2026, 12, 11, 7, 30, tzinfo=datetime.UTC)


class _DateTime:
    UTC = datetime.UTC

    @staticmethod
    def now(tz: datetime.tzinfo | None = None) -> datetime.datetime:
        return UTC_INSTANT.astimezone(tz) if tz is not None else UTC_INSTANT


class _DatetimeModule:
    UTC = datetime.UTC
    date = datetime.date
    datetime = _DateTime


def test_inject_system_prompt_uses_the_computer_timezone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.agents.prompt_utils.datetime", _DatetimeModule)
    previous = os.environ.get("TZ")
    try:
        monkeypatch.setenv("TZ", "Pacific/Honolulu")
        time.tzset()
        honolulu = inject_system_prompt_placeholders("{{current_date}}")
        monkeypatch.setenv("TZ", "Asia/Tokyo")
        time.tzset()
        tokyo = inject_system_prompt_placeholders("{{current_date}}")
    finally:
        if previous is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous
        time.tzset()
    assert honolulu == "Thursday, December 10, 2026"
    assert tokyo == "Friday, December 11, 2026"


def test_inject_system_prompt_replaces_iteration_count() -> None:
    assert (
        inject_system_prompt_placeholders(
            "Current Iteration: {{iteration_count}}",
            iteration_count=3,
            max_iterations=5,
        )
        == "Current Iteration: 3"
    )


def test_inject_system_prompt_uses_final_on_max_iteration() -> None:
    assert (
        inject_system_prompt_placeholders(
            "Current Iteration: {{iteration_count}}",
            iteration_count=5,
            max_iterations=5,
        )
        == "Current Iteration: FINAL"
    )


def test_inject_system_prompt_keeps_iteration_placeholder_by_default() -> None:
    assert (
        inject_system_prompt_placeholders("Current Iteration: {{iteration_count}}")
        == "Current Iteration: {{iteration_count}}"
    )


def test_training_data_cutoff_date_constant() -> None:
    assert TRAINING_DATA_CUTOFF_DATE == "2025-01-01"


def test_inject_system_prompt_replaces_cutoff_and_days_since_training(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.agents.prompt_utils.datetime", _DatetimeModule)
    previous = os.environ.get("TZ")
    try:
        monkeypatch.setenv("TZ", "UTC")
        time.tzset()
        rendered = inject_system_prompt_placeholders(
            "Cutoff: {{cutoff_date}}; Days: {{days_since_training}}"
        )
    finally:
        if previous is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous
        time.tzset()
    assert rendered == "Cutoff: Wednesday, January 01, 2025; Days: 709"


@pytest.mark.parametrize(
    ("system_name", "label"),
    [
        ("Windows", "Windows"),
        ("Darwin", "MacOS"),
        ("Linux", "Linux"),
        ("FreeBSD", "Linux"),
    ],
)
def test_inject_system_prompt_replaces_operating_system(
    monkeypatch: pytest.MonkeyPatch,
    system_name: str,
    label: str,
) -> None:
    monkeypatch.setattr(
        "src.core.agents.prompt_utils.platform.system",
        lambda: system_name,
    )
    assert inject_system_prompt_placeholders("OS: {{operating_system}}") == f"OS: {label}"


def test_inject_system_prompt_replaces_current_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        "src.core.agents.prompt_utils.Path.cwd",
        lambda: tmp_path,
    )
    assert inject_system_prompt_placeholders("PWD: {{current_directory}}") == f"PWD: {tmp_path}"


def test_inject_system_prompt_omits_empty_local_user_context() -> None:
    assert (
        inject_system_prompt_placeholders("X{{local_user_context}}Y", local_user_context="") == "XY"
    )
    assert (
        inject_system_prompt_placeholders(
            "X{{local_user_context}}Y",
            local_user_context="   ",
        )
        == "XY"
    )


def test_inject_system_prompt_keeps_local_user_context_placeholder_by_default() -> None:
    assert (
        inject_system_prompt_placeholders("X{{local_user_context}}Y") == "X{{local_user_context}}Y"
    )


def test_inject_system_prompt_includes_local_user_context_section() -> None:
    rendered = inject_system_prompt_placeholders(
        "X{{local_user_context}}Y",
        local_user_context="Prefer short answers",
    )
    assert rendered == "X## Chat Context Provided By User\nPrefer short answersY"


def test_inject_system_prompt_keeps_single_blank_when_local_user_context_omitted() -> None:
    template = "OS\n\n{{local_user_context}}\n\nNEXT"
    assert inject_system_prompt_placeholders(template, local_user_context="") == "OS\n\nNEXT"
    assert (
        inject_system_prompt_placeholders(
            template,
            local_user_context="Prefer short answers",
        )
        == "OS\n\n## Chat Context Provided By User\nPrefer short answers\n\nNEXT"
    )


def test_inject_system_prompt_omits_empty_global_user_context() -> None:
    assert (
        inject_system_prompt_placeholders(
            "X{{global_user_context}}Y",
            global_user_context="",
        )
        == "XY"
    )
    assert (
        inject_system_prompt_placeholders(
            "X{{global_user_context}}Y",
            global_user_context="   ",
        )
        == "XY"
    )


def test_inject_system_prompt_keeps_global_user_context_placeholder_by_default() -> None:
    assert (
        inject_system_prompt_placeholders("X{{global_user_context}}Y")
        == "X{{global_user_context}}Y"
    )


def test_inject_system_prompt_includes_global_user_context_section() -> None:
    rendered = inject_system_prompt_placeholders(
        "X{{global_user_context}}Y",
        global_user_context="Prefer short answers",
    )
    assert rendered == "X## Global Context Provided By User\nPrefer short answersY"


def test_inject_system_prompt_keeps_single_blank_when_global_user_context_omitted() -> None:
    template = "OS\n\n{{global_user_context}}\n\nNEXT"
    assert inject_system_prompt_placeholders(template, global_user_context="") == "OS\n\nNEXT"
    assert (
        inject_system_prompt_placeholders(
            template,
            global_user_context="Prefer short answers",
        )
        == "OS\n\n## Global Context Provided By User\nPrefer short answers\n\nNEXT"
    )


def test_inject_system_prompt_renders_global_then_local_context() -> None:
    template = "OS\n\n{{global_user_context}}\n\n{{local_user_context}}\n\nNEXT"
    assert (
        inject_system_prompt_placeholders(
            template,
            global_user_context="",
            local_user_context="",
        )
        == "OS\n\nNEXT"
    )
    assert inject_system_prompt_placeholders(
        template,
        global_user_context="Always cite sources",
        local_user_context="Prefer short answers",
    ) == (
        "OS\n\n## Global Context Provided By User\nAlways cite sources\n\n"
        "## Chat Context Provided By User\nPrefer short answers\n\nNEXT"
    )
