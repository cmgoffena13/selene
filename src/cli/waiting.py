import contextlib
import secrets
import sys
import threading
from collections.abc import Callable
from typing import TextIO

_PARTIAL = " ▏▎▍▌▋▊▉"
THINKING_PHRASES = [
    "Defying the Elders…",
    "Searching the Archives…",
    "Hunting the Lycans…",
    "Feeding my Hunger…",
    "Protecting the Coven…",
    "Withholding my Judgement…",
    "Honoring the Bloodlines…",
    "Seeking the Truth…",
    "Avenging my Family…",
    "Hiding from Mortals…",
]


def render_bar(current: int, total: int, width: int) -> str:
    slots = (
        width * 8
        if not total or current >= total
        else min(width * 8 - 1, round(width * 8 * current / total))
    )
    full, rem = divmod(slots, 8)
    partial = _PARTIAL[rem] if rem else ""
    used = full + (1 if rem else 0)
    return "█" * full + partial + " " * (width - used)


LETTER_INTERVAL = 0.04


def waiting_frame(step: int, phrase: str) -> str:
    return phrase[: (step % len(phrase)) + 1]


class ProgressBar:
    def __init__(
        self,
        total: int,
        *,
        label: str = "",
        width: int = 36,
        stream: TextIO | None = None,
        enabled: bool | None = None,
    ) -> None:
        self.total = total
        self.label = label
        self.width = width
        self.stream = sys.stderr if stream is None else stream
        self.current = 0
        self.enabled = self.stream.isatty() if enabled is None else enabled

    def update(self, current: int) -> None:
        self.current = current
        if self.enabled and self.total > 0:
            bar = render_bar(self.current, self.total, self.width)
            percent = min(100, int(100 * self.current / self.total))
            prefix = f"{self.label} " if self.label else ""
            self.stream.write(f"\r{prefix}[{bar}] {percent:3d}%")
            self.stream.flush()

    def finish(self) -> None:
        if self.enabled and self.total > 0:
            self.update(self.total)
            self.stream.write("\n")
            self.stream.flush()


class Waiting:
    def __init__(
        self,
        *,
        stream: TextIO | None = None,
        enabled: bool | None = None,
        interval: float = LETTER_INTERVAL,
        hold: float = 0.8,
        phrase: str | None = None,
        on_frame: Callable[[str], None] | None = None,
        cancel: threading.Event | None = None,
    ) -> None:
        self.stream = sys.stderr if stream is None else stream
        self.on_frame = on_frame
        self.enabled = self.stream.isatty() if enabled is None else enabled
        if on_frame is not None and enabled is None:
            self.enabled = True
        self.interval = interval
        self.hold = hold
        self.phrase = secrets.choice(THINKING_PHRASES) if phrase is None else phrase
        self._cancel = cancel
        self._step = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def tick(self) -> None:
        if self.enabled:
            frame = waiting_frame(self._step, self.phrase)
            self._step += 1
            if self.on_frame is None:
                pad = " " * (len(self.phrase) - len(frame))
                self.stream.write(f"\r{frame}{pad}")
                self.stream.flush()
            else:
                try:
                    self.on_frame(frame)
                except RuntimeError:
                    self._stop.set()

    def start(self) -> None:
        if self.enabled and self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join()
            self._thread = None
            if self.on_frame is None:
                self.stream.write("\r\033[K")
                self.stream.flush()
            else:
                with contextlib.suppress(RuntimeError):
                    self.on_frame("")

    def _cancelled(self) -> bool:
        return self._cancel is not None and self._cancel.is_set()

    def _loop(self) -> None:
        while not self._stop.is_set() and not self._cancelled():
            self.tick()
            shown = waiting_frame(self._step - 1, self.phrase)
            delay = self.hold if shown == self.phrase else self.interval
            self._stop.wait(delay)
