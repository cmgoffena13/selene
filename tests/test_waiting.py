import io
import threading
import time

from src.cli.waiting import (
    THINKING_PHRASES,
    ProgressBar,
    Waiting,
    render_bar,
    waiting_frame,
)
from tests.fixtures.progress_bar import (
    RENDER_EMPTY,
    RENDER_FULL,
    RENDER_HALF_WIDTH_10,
    RENDER_PARTIAL,
)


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


def test_waiting_frame_repeats_one_phrase() -> None:
    phrase = THINKING_PHRASES[0]
    assert waiting_frame(0, phrase) == phrase[:1]
    assert waiting_frame(1, phrase) == phrase[:2]
    assert waiting_frame(len(phrase) - 1, phrase) == phrase
    assert waiting_frame(len(phrase), phrase) == phrase[:1]


def test_waiting_sends_frames_to_the_callback() -> None:
    frames: list[str] = []
    phrase = THINKING_PHRASES[0]
    waiter = Waiting(enabled=True, phrase=phrase, on_frame=frames.append)
    waiter.tick()
    waiter.tick()
    assert frames == [phrase[:1], phrase[:2]]


def test_waiting_ticks_phrases_letter_by_letter() -> None:
    stream = io.StringIO()
    phrase = THINKING_PHRASES[0]
    waiter = Waiting(stream=stream, enabled=True, phrase=phrase)
    waiter.tick()
    waiter.tick()
    waiter.tick()
    waiter.stop()
    output = stream.getvalue()
    assert f"\r{phrase[:1]}" in output
    assert f"\r{phrase[:2]}" in output
    assert f"\r{phrase[:3]}" in output
    assert THINKING_PHRASES[1] not in output


def test_waiting_repeats_the_chosen_phrase() -> None:
    stream = io.StringIO()
    phrase = THINKING_PHRASES[3]
    waiter = Waiting(stream=stream, enabled=True, phrase=phrase)
    for _ in range(len(phrase) + 1):
        waiter.tick()
    output = stream.getvalue()
    assert output.count(f"\r{phrase[:1]} ") >= 2
    assert phrase in output
    assert THINKING_PHRASES[4] not in output


def test_waiting_animates_until_stopped() -> None:
    stream = io.StringIO()
    phrase = THINKING_PHRASES[0]
    waiter = Waiting(stream=stream, enabled=True, interval=0.01, hold=0.01, phrase=phrase)
    waiter.start()
    deadline = time.monotonic() + 1
    while phrase not in stream.getvalue() and time.monotonic() < deadline:
        time.sleep(0.01)
    waiter.stop()
    output = stream.getvalue()
    assert phrase in output
    assert output.endswith("\r\033[K")


def test_waiting_silent_when_disabled() -> None:
    stream = io.StringIO()
    waiter = Waiting(stream=stream, enabled=False, interval=0.01)
    waiter.tick()
    waiter.start()
    waiter.stop()
    assert stream.getvalue() == ""


def test_waiting_stops_quietly_when_on_frame_raises() -> None:
    def boom(_frame: str) -> None:
        raise RuntimeError("App is not running")

    waiter = Waiting(
        enabled=True,
        phrase=THINKING_PHRASES[0],
        on_frame=boom,
        interval=0.01,
        hold=0.01,
    )
    waiter.start()
    deadline = time.monotonic() + 1
    while not waiter._stop.is_set() and time.monotonic() < deadline:
        time.sleep(0.01)
    waiter.stop()
    assert waiter._thread is None


def test_waiting_stops_when_cancel_event_is_set() -> None:
    frames: list[str] = []
    cancel = threading.Event()
    waiter = Waiting(
        enabled=True,
        phrase=THINKING_PHRASES[0],
        on_frame=frames.append,
        interval=0.01,
        hold=0.01,
        cancel=cancel,
    )
    waiter.start()
    deadline = time.monotonic() + 1
    while not frames and time.monotonic() < deadline:
        time.sleep(0.01)
    cancel.set()
    deadline = time.monotonic() + 1
    while waiter._thread is not None and waiter._thread.is_alive() and time.monotonic() < deadline:
        time.sleep(0.01)
    waiter.stop()
    assert frames
    assert waiter._thread is None
