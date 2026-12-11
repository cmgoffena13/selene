import datetime
import os
import time

import pytest

from src.core.agents.prompt_utils import inject_system_prompt_placeholders

UTC_INSTANT = datetime.datetime(2026, 12, 11, 7, 30, tzinfo=datetime.UTC)


class _DateTime:
    UTC = datetime.UTC

    @staticmethod
    def now(tz: datetime.tzinfo | None = None) -> datetime.datetime:
        return UTC_INSTANT.astimezone(tz) if tz is not None else UTC_INSTANT


class _DatetimeModule:
    UTC = datetime.UTC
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
