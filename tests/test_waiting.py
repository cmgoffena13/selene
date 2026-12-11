import io
import time

from src.cli.waiting import ProgressBar, Waiting, render_bar, waiting_frame
from tests.fixtures.progress_bar import (
    RENDER_EMPTY,
    RENDER_FULL,
    RENDER_HALF_WIDTH_10,
    RENDER_PARTIAL,
)
from tests.fixtures.waiting import WAITING_DOT, WAITING_DOTS, WAITING_ELLIPSIS, WAITING_GAP


def test_progress_bar_renders_oldschool_meter() -> None:
    stream = io.StringIO()
    bar = ProgressBar(10, label="Indexing", width=10, stream=stream, enabled=True)
    bar.update(0)
    assert "0%" in stream.getvalue()
    bar.update(5)
    bar.finish()
    output = stream.getvalue()
    assert "Indexing" in output
    assert RENDER_HALF_WIDTH_10 in output
    assert "50%" in output
    assert "5/10" not in output
    assert output.endswith("\n")


def test_render_bar_moves_with_small_percent_steps() -> None:
    assert render_bar(0, 100, 10) == RENDER_EMPTY
    assert render_bar(1, 100, 10) == RENDER_PARTIAL
    assert render_bar(5, 100, 10) != render_bar(1, 100, 10)
    assert render_bar(100, 100, 10) == RENDER_FULL


def test_progress_bar_silent_when_disabled() -> None:
    stream = io.StringIO()
    bar = ProgressBar(4, label="Indexing", stream=stream, enabled=False)
    bar.update(2)
    bar.finish()
    assert stream.getvalue() == ""


def test_progress_bar_handles_empty_total() -> None:
    stream = io.StringIO()
    bar = ProgressBar(0, label="Indexing", stream=stream, enabled=True)
    bar.update(0)
    bar.finish()
    assert stream.getvalue() == ""


def test_waiting_frame_repeats_ellipsis() -> None:
    assert waiting_frame(0) == WAITING_GAP
    assert waiting_frame(1) == WAITING_DOT
    assert waiting_frame(2) == WAITING_DOTS
    assert waiting_frame(3) == WAITING_ELLIPSIS
    assert waiting_frame(4) == WAITING_GAP


def test_waiting_ticks_dots_until_stopped() -> None:
    stream = io.StringIO()
    waiter = Waiting(stream=stream, enabled=True)
    waiter.tick()
    waiter.tick()
    waiter.tick()
    waiter.tick()
    waiter.stop()
    output = stream.getvalue()
    assert f"\r{WAITING_GAP}" in output
    assert f"\r{WAITING_DOT}" in output
    assert f"\r{WAITING_DOTS}" in output
    assert f"\r{WAITING_ELLIPSIS}" in output


def test_waiting_animates_until_stopped() -> None:
    stream = io.StringIO()
    waiter = Waiting(stream=stream, enabled=True, interval=0.01)
    waiter.start()
    deadline = time.monotonic() + 1
    while WAITING_ELLIPSIS not in stream.getvalue() and time.monotonic() < deadline:
        time.sleep(0.01)
    waiter.stop()
    output = stream.getvalue()
    assert WAITING_ELLIPSIS in output
    assert output.endswith("\r     \r")


def test_waiting_silent_when_disabled() -> None:
    stream = io.StringIO()
    waiter = Waiting(stream=stream, enabled=False, interval=0.01)
    waiter.tick()
    waiter.start()
    waiter.stop()
    assert stream.getvalue() == ""
