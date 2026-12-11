import secrets
import sys
import threading
from typing import TextIO

_PARTIAL = " ▏▎▍▌▋▊▉"
THINKING_PHRASES = [
    "Asking the Elders…",
    "Searching the Archives…",
    "Hunting the Lycans…",
    "Feeding my Hunger…",
    "Protecting the Coven…",
    "Withholding my Judgement…",
    "Honoring the Bloodlines…",
    "Seeking the Truth…",
    "Avenging my Family…",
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
        interval: float = 0.04,
        hold: float = 0.8,
        phrase: str | None = None,
    ) -> None:
        self.stream = sys.stderr if stream is None else stream
        self.enabled = self.stream.isatty() if enabled is None else enabled
        self.interval = interval
        self.hold = hold
        self.phrase = secrets.choice(THINKING_PHRASES) if phrase is None else phrase
        self._step = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def tick(self) -> None:
        if self.enabled:
            frame = waiting_frame(self._step, self.phrase)
            self._step += 1
            pad = " " * (len(self.phrase) - len(frame))
            self.stream.write(f"\r{frame}{pad}")
            self.stream.flush()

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
            blank = " " * len(self.phrase)
            self.stream.write(f"\r{blank}\r")
            self.stream.flush()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.tick()
            shown = waiting_frame(self._step - 1, self.phrase)
            delay = self.hold if shown == self.phrase else self.interval
            self._stop.wait(delay)
