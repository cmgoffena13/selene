import contextlib
import datetime
import re
import time
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

import orjson
from textual import events, on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.screen import ModalScreen
from textual.style import Style
from textual.theme import Theme
from textual.timer import Timer
from textual.widgets import Input, Label, Markdown, Select, Static, TextArea
from textual.widgets._select import SelectOverlay
from textual.worker import WorkerState, get_current_worker
from thoughtflow import CHAT, MEMORY

from src.cli.chat.clipboard import copy_text_to_system_clipboard
from src.cli.chat.file_drop import (
    dropped_paths_from_paste,
    format_dropped_paths,
    rewritten_file_drop_text,
    spaced_file_drop_insertion,
)
from src.cli.chat.search import (
    CHAT_SEARCH_HIT_CLASS,
    CHAT_SEARCH_INPUT_ID,
    CHAT_SEARCH_ROW_ID,
    ChatSearchInput,
    matching_row_indexes,
    visible_widget_text,
)
from src.cli.chat.sessions import (
    create_chat_session_index,
    delete_chat_session,
    latest_chat_session_filename,
    list_chat_sessions_index,
    load_session_user_context,
    new_chat_session_path,
    prune_expired_chat_sessions,
    prune_missing_chat_sessions,
    resolve_chat_session_path,
    save_session_user_context,
)
from src.cli.chat.theme import footer_theme_variables, textual_palette
from src.core.agents.selene.agent import Selene, _RevealStreamLLM
from src.core.config import read_config, set_config_value, unset_config_value
from src.core.llm import ollama_tokens_per_second
from src.settings import get_config

FIRST_PROMPT_PREVIEW_LEN = 50
FILE_DROP_REWRITE_DELAY = 0.15
DEBUG_SCROLL_LINES = 8
TRANSCRIPT_SCROLL_LINES = 8
THINKING_DEFAULT_VALUE = "default"
THINKING_SELECT_OPTIONS: tuple[tuple[str, str], ...] = (
    ("Effort: default", "default"),
    ("Effort: low", "low"),
    ("Effort: medium", "medium"),
    ("Effort: high", "high"),
    ("Effort: none", "none"),
)
_URL_SPLIT = re.compile(r"(https?://\S+)")
_MARKDOWN_FENCE_SPLIT = re.compile(r"(```.*?```)", re.DOTALL)
_INLINE_CODE_URL = re.compile(r"`+(https?://[^`\s]+)`+")


def format_binding_key(key: str) -> str:
    formatted = key
    if key == "escape":
        formatted = "esc"
    elif key.startswith("ctrl+"):
        formatted = f"^{key.removeprefix('ctrl+')}"
    return formatted


def format_command_footer(
    bindings: Sequence[Binding | tuple[str, str] | tuple[str, str, str]],
) -> str:
    parts = [
        f"{format_binding_key(binding.key)}: {binding.description}"
        for binding in bindings
        if isinstance(binding, Binding) and binding.show and binding.description
    ]
    return " | ".join(parts)


def thinking_select_value(effort: str | None) -> str:
    return THINKING_DEFAULT_VALUE if effort is None else effort


def format_memory_debug(memory: MEMORY) -> str:
    return orjson.dumps(memory.get_msgs(), option=orjson.OPT_INDENT_2).decode()


def format_token_usage(
    prompt_tokens: int,
    completion_tokens: int,
    rate: float = 0.0,
    elapsed_seconds: float = 0.0,
    work_tokens: int = 0,
) -> str:
    label = ""
    if prompt_tokens or completion_tokens or work_tokens:
        label = f"{prompt_tokens} in · {completion_tokens} out"
        if work_tokens:
            label = f"{prompt_tokens} in · {work_tokens} mid · {completion_tokens} out"
        if rate > 0:
            label = f"{label} · {rate:.1f} tok/s"
        if elapsed_seconds > 0:
            label = f"{label} · {elapsed_seconds:.1f}s"
    return label


def format_message_timestamp(when: datetime.datetime) -> str:
    return when.astimezone().strftime("%b %d, %I:%M %p").replace(" 0", " ")


def message_timestamp_label(raw: object = "") -> str:
    when = datetime.datetime.now(datetime.UTC)
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = datetime.datetime.fromisoformat(raw.strip())
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=datetime.UTC)
            when = parsed
        except ValueError:
            when = datetime.datetime.now(datetime.UTC)
    return format_message_timestamp(when)


def usage_token_count(usage: object, key: str) -> int:
    count = 0
    if isinstance(usage, dict):
        count = int(usage.get(key) or 0)
    return count


def turn_usage_counts(usages: Sequence[tuple[int, int]]) -> tuple[int, int, int]:
    prompt_tokens = 0
    completion_tokens = 0
    work_tokens = 0
    if usages:
        prompt_tokens = usages[0][0]
        completion_tokens = usages[-1][1]
        work_tokens = (
            sum(prompt + completion for prompt, completion in usages)
            - prompt_tokens
            - completion_tokens
        )
    return prompt_tokens, completion_tokens, work_tokens


class DebugMemoryScroll(VerticalScroll):
    SCROLL_STEP = DEBUG_SCROLL_LINES

    def action_scroll_up(self) -> None:
        self.scroll_relative(y=-self.SCROLL_STEP, animate=False)

    def action_scroll_down(self) -> None:
        self.scroll_relative(y=self.SCROLL_STEP, animate=False)

    def action_scroll_left(self) -> None:
        self.scroll_relative(x=-self.SCROLL_STEP, animate=False)

    def action_scroll_right(self) -> None:
        self.scroll_relative(x=self.SCROLL_STEP, animate=False)


class DebugMemoryScreen(ModalScreen[None]):
    AUTO_FOCUS = "#debug_memory_scroll"
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "dismiss", "Close", priority=True),
        Binding("ctrl+y", "dismiss", "Close", priority=True),
    ]

    def __init__(self, text: str) -> None:
        super().__init__()
        self._text = text

    def compose(self) -> ComposeResult:
        with Vertical(id="debug_memory_panel"):
            yield Label("Thoughtflow Memory", id="debug_memory_title")
            with DebugMemoryScroll(id="debug_memory_scroll", can_focus=True):
                yield Static(self._text, id="debug_memory_body", markup=False)
            yield Static(
                format_command_footer([Binding("ctrl+y", "dismiss", "Exit")]),
                id="debug_memory_help",
            )

    def on_mount(self) -> None:
        scroll = self.query_one("#debug_memory_scroll", DebugMemoryScroll)
        scroll.focus()
        self.call_after_refresh(scroll.scroll_end, animate=False)


class GlobalUserContextView(TextArea):
    def __init__(self, text: str = "") -> None:
        super().__init__(
            text,
            id="global_user_context_view",
            soft_wrap=True,
            tab_behavior="focus",
            read_only=True,
            show_line_numbers=False,
            highlight_cursor_line=False,
        )

    def on_mount(self) -> None:
        self._bindings.key_to_bindings.pop("ctrl+v", None)


class UserContextEditor(TextArea):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("ctrl+a,super+a", "select_all", "Select all", show=False, priority=True),
    ]

    def __init__(self, text: str = "") -> None:
        super().__init__(
            text,
            id="user_context_editor",
            soft_wrap=True,
            tab_behavior="focus",
            show_line_numbers=False,
            highlight_cursor_line=False,
        )

    def on_mount(self) -> None:
        self._bindings.key_to_bindings.pop("ctrl+v", None)

    async def _on_key(self, event: events.Key) -> None:
        if event.key in ("enter", "ctrl+m"):
            event.prevent_default()
            event.stop()
            if isinstance(self.app, ChatApp) and isinstance(self.screen, UserContextScreen):
                self.screen.save_and_dismiss()
        else:
            await super()._on_key(event)


class UserContextScreen(ModalScreen[None]):
    AUTO_FOCUS = "#user_context_editor"
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("escape", "dismiss", "Close", priority=True),
        Binding("ctrl+v", "dismiss", "Close", priority=True),
    ]

    def __init__(self, text: str, *, global_text: str, session_filename: str) -> None:
        super().__init__()
        self._text = text
        self._global_text = global_text
        self._session_filename = session_filename

    def compose(self) -> ComposeResult:
        with Vertical(id="user_context_panel"):
            yield Label(
                "Global Context - Tell Selene about yourself (set in config)",
                id="global_user_context_title",
            )
            yield GlobalUserContextView(self._global_text)
            yield Label(
                "Chat Context - Guide Selene in this specific conversation",
                id="user_context_title",
            )
            yield UserContextEditor(self._text)
            yield Static(
                format_command_footer(
                    [
                        Binding("ctrl+v", "dismiss", "Exit"),
                        Binding("enter", "submit", "Submit"),
                    ]
                ),
                id="user_context_help",
            )

    def save_and_dismiss(self) -> None:
        editor = self.query_one("#user_context_editor", UserContextEditor)
        save_session_user_context(self._session_filename, editor.text)
        self.dismiss()


def assistant_markdown_with_clickable_urls(text: str) -> str:
    return "".join(
        part if part.startswith("```") else _INLINE_CODE_URL.sub(r"\1", part)
        for part in _MARKDOWN_FENCE_SPLIT.split(text)
    )


def _message_content_with_links(text: str) -> Content:
    parts = _URL_SPLIT.split(text)
    merged: Content | None = None
    for part in parts:
        if part:
            if part.startswith(("http://", "https://")):
                url = part.rstrip(".,;:!?)")
                tail = part[len(url) :]
                chunk = Content.styled(url, Style(link=url)) + Content(tail)
            else:
                chunk = Content(part)
            merged = chunk if merged is None else merged + chunk
    return merged if merged is not None else Content("")


class MessageBubble(Vertical):
    def __init__(self, text: str, *, role: str) -> None:
        self.role = role
        self.text = text
        super().__init__()
        self._markdown_mode = role == "assistant"
        if self._markdown_mode:
            self._body: Markdown | Static = Markdown(
                assistant_markdown_with_clickable_urls(text),
                classes="bubble_body",
            )
        else:
            self._body = Static(
                _message_content_with_links(text),
                classes="bubble_body",
                markup=False,
            )
        self._content = Vertical(self._body, classes="bubble_content")
        self.add_class("bubble")
        self.add_class(role)

    def compose(self) -> ComposeResult:
        yield self._content

    def set_text(self, text: str) -> None:
        self.text = text
        if self._markdown_mode and isinstance(self._body, Markdown):
            self.call_later(self._apply_markdown, text)
        elif isinstance(self._body, Static):
            self._body.update(_message_content_with_links(text))

    async def _apply_markdown(self, text: str) -> None:
        if isinstance(self._body, Markdown):
            await self._body.update(assistant_markdown_with_clickable_urls(text))


class MessageRow(Vertical):
    def __init__(
        self,
        bubble: MessageBubble,
        *,
        role: str,
        align_left: bool | None = None,
    ) -> None:
        super().__init__()
        self.bubble = bubble
        self.role = role
        self._align_left = role == "user" if align_left is None else align_left
        self._show_timestamp = role == "user"
        self._usage = Static("", classes="bubble_usage")
        self._usage_label = ""
        self._timestamp = Static("", classes="bubble_timestamp")
        self._timestamp_label = ""
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.work_tokens = 0
        self.add_class("row")
        self.add_class(role)

    def compose(self) -> ComposeResult:
        spacer = Static("", classes="spacer")
        if self._align_left:
            yield Horizontal(self.bubble, spacer, classes="bubble_line")
        else:
            yield Horizontal(spacer, self.bubble, classes="bubble_line")
        if self._show_timestamp:
            meta_spacer = Static("", classes="spacer")
            yield Horizontal(self._timestamp, meta_spacer, classes="bubble_meta_line")
        else:
            yield self._usage

    def set_usage(self, label: str) -> None:
        self._usage_label = label
        self._usage.update(label)

    def set_timestamp(self, label: str) -> None:
        self._timestamp_label = label
        self._timestamp.update(label)

    def on_mount(self) -> None:
        if self._show_timestamp:
            self._timestamp.update(self._timestamp_label)
        else:
            self._usage.update(self._usage_label)


class CommandPrompt(TextArea):
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("ctrl+a,super+a", "select_all", "Select all", show=False, priority=True),
    ]

    def __init__(
        self,
        *,
        placeholder: str = "",
        name: str | None = None,
        widget_id: str | None = None,
        classes: str | None = None,
        disabled: bool = False,
    ) -> None:
        super().__init__(
            placeholder=placeholder,
            name=name,
            id=widget_id,
            classes=classes,
            disabled=disabled,
            soft_wrap=True,
            compact=True,
            tab_behavior="focus",
            show_line_numbers=False,
            highlight_cursor_line=False,
        )

    def on_mount(self) -> None:
        self._bindings.key_to_bindings.pop("ctrl+d", None)
        self._bindings.key_to_bindings.pop("ctrl+y", None)
        self._bindings.key_to_bindings.pop("ctrl+e", None)
        self._bindings.key_to_bindings.pop("ctrl+v", None)
        self._bindings.key_to_bindings.pop("ctrl+c", None)
        self._bindings.key_to_bindings.pop("ctrl+q", None)
        self._file_drop_timer: Timer | None = None

    def _schedule_file_drop_rewrite(self) -> None:
        timer = self._file_drop_timer
        if timer is not None:
            timer.stop()
        self._file_drop_timer = self.set_timer(
            FILE_DROP_REWRITE_DELAY,
            self._apply_file_drop_rewrite,
        )

    def _apply_file_drop_rewrite(self) -> None:
        rewritten = rewritten_file_drop_text(self.text)
        if rewritten is not None and rewritten != self.text:
            self.text = rewritten
            self.move_cursor(self.document.end)

    async def _on_paste(self, event: events.Paste) -> None:
        paths = dropped_paths_from_paste(event.text)
        if paths:
            event.prevent_default()
            event.stop()
            start, end = sorted(self.selection)
            before = self.get_text_range((0, 0), start)
            after = self.get_text_range(end, self.document.end)
            insertion = spaced_file_drop_insertion(
                before,
                after,
                format_dropped_paths(paths),
            )
            result = self.replace(
                insertion,
                start,
                end,
                maintain_selection_offset=False,
            )
            self.move_cursor(result.end_location)
            self.focus()
        else:
            event.prevent_default()
            event.stop()
            await super()._on_paste(event)

    async def _on_key(self, event: events.Key) -> None:
        if event.key == "shift+enter":
            event.prevent_default()
            event.stop()
            self.insert("\n")
        elif event.key in ("enter", "ctrl+m"):
            event.prevent_default()
            event.stop()
            self._apply_file_drop_rewrite()
            text = self.text.strip()
            if text and isinstance(self.app, ChatApp):
                self.text = ""
                self.app.submit_user_text(text)
        elif event.key in ("up", "down") and isinstance(self.app, ChatApp):
            event.prevent_default()
            event.stop()
            delta = -TRANSCRIPT_SCROLL_LINES if event.key == "up" else TRANSCRIPT_SCROLL_LINES
            self.app.query_one("#transcript", VerticalScroll).scroll_relative(
                y=delta,
                animate=False,
            )
        else:
            await super()._on_key(event)
            self._schedule_file_drop_rewrite()


class ThinkingSelect(Select[str]):
    def _focus_chat_prompt(self) -> None:
        self.app.query_one("#prompt", CommandPrompt).focus()

    @on(SelectOverlay.UpdateSelection)
    def _return_to_prompt_after_choice(self, event: SelectOverlay.UpdateSelection) -> None:
        del event
        self.app.call_after_refresh(self._focus_chat_prompt)


class ChatApp(App[None]):
    CSS_PATH = "chat_app.tcss"
    AUTO_FOCUS = "#prompt"
    BINDINGS: ClassVar[list[Binding | tuple[str, str] | tuple[str, str, str]]] = [
        Binding("ctrl+q", "quit", "Quit", priority=True),
        Binding("escape", "quit", "Quit", show=False, priority=True),
        Binding("ctrl+s", "show_sessions", "Show Sessions", priority=True),
        Binding("ctrl+n", "new_chat", "New Session", priority=True),
        Binding("ctrl+d", "delete_session", "Delete Session", priority=True),
        Binding("ctrl+e", "show_thinking_mode", "Effort Level", priority=True),
        Binding("ctrl+v", "show_user_context", "View Context", priority=True),
        Binding("ctrl+f", "toggle_chat_search", "Find", show=False, priority=True),
        Binding("ctrl+c", "cancel_response", "Cancel", show=False, priority=True),
        Binding("ctrl+y", "show_debug_memory", "Debug Memory", show=False, priority=True),
    ]

    def __init__(
        self,
        *,
        watch_css: bool = False,
    ) -> None:
        super().__init__(watch_css=watch_css)
        self.memory = MEMORY()
        self._current_session_path = new_chat_session_path()
        self.chat = CHAT(
            agent=self._make_agent(),
            memory=self.memory,
            channel="webapp",
        )
        self._chat_search_matches: list[int] = []
        self._chat_search_index = 0
        self._reply_bubble: MessageBubble | None = None
        self._reply_text = ""
        self._response_cancelled = False
        self._thinking_select_ready = False
        self._pending_agent_rebuild = False
        self._turn_tokens_per_second = 0.0
        self._turn_elapsed_seconds = 0.0
        self._turn_started_at = 0.0

    def copy_to_clipboard(self, text: str) -> None:
        super().copy_to_clipboard(text)
        copy_text_to_system_clipboard(text)

    def _make_agent(self) -> Selene:
        return Selene(
            reveal=self._reveal_character,
            wait=self._show_waiting,
            user_context_loader=self._load_current_user_context,
        )

    def _bind_turn_cancel(self) -> None:
        llm = self.chat.agent.llm
        if isinstance(llm, _RevealStreamLLM):
            llm.cancel_event = get_current_worker().cancelled_event

    def _clear_turn_cancel(self) -> None:
        llm = self.chat.agent.llm
        if isinstance(llm, _RevealStreamLLM):
            llm.cancel_event = None

    def _llm_eval_totals(self) -> tuple[int, int]:
        llm = self.chat.agent.llm
        return (
            int(getattr(llm, "eval_count", 0) or 0),
            int(getattr(llm, "eval_duration_ns", 0) or 0),
        )

    def _reset_llm_eval_totals(self) -> None:
        llm = self.chat.agent.llm
        if hasattr(llm, "eval_count"):
            llm.eval_count = 0
        if hasattr(llm, "eval_duration_ns"):
            llm.eval_duration_ns = 0

    def _run_agent_turn(self, text: str) -> object:
        self._bind_turn_cancel()
        self._reset_llm_eval_totals()
        self._turn_started_at = time.perf_counter()
        try:
            result = self.chat.turn(text)
        finally:
            self._clear_turn_cancel()
        eval_count, eval_duration_ns = self._llm_eval_totals()
        self._turn_elapsed_seconds = time.perf_counter() - self._turn_started_at
        self._turn_tokens_per_second = ollama_tokens_per_second(eval_count, eval_duration_ns)
        return result

    def _load_current_user_context(self) -> str:
        return load_session_user_context(self._current_session_path.name)

    def on_mount(self) -> None:
        palette = textual_palette(getattr(self.console, "color_system", None))
        app_theme = Theme(
            name="selene-dark",
            primary=palette["main"],
            secondary=palette["panel"],
            accent=palette["border"],
            foreground=palette["main"],
            background=palette["background"],
            surface=palette["surface"],
            panel=palette["panel"],
            dark=True,
            variables=footer_theme_variables(palette),
        )
        self.register_theme(app_theme)
        self.theme = app_theme.name
        prune_expired_chat_sessions()
        prune_missing_chat_sessions()
        latest = latest_chat_session_filename()
        if latest is not None:
            self._load_session_file(latest)
        else:
            self._refresh_session_dropdown()
        self._sync_thinking_select()
        self._thinking_select_ready = True
        self.query_one(f"#{CHAT_SEARCH_ROW_ID}").display = False

    def compose(self) -> ComposeResult:
        with Vertical(id="chat_root"):
            with Horizontal(id="session_controls"):
                yield Select[str]([], prompt="Sessions", id="session_select")
                yield ThinkingSelect(
                    list(THINKING_SELECT_OPTIONS),
                    value=thinking_select_value(read_config().OLLAMA_MODEL_REASONING_EFFORT),
                    prompt="Effort",
                    id="thinking_select",
                    allow_blank=False,
                )
            yield VerticalScroll(id="transcript")
            with Horizontal(id=CHAT_SEARCH_ROW_ID):
                yield ChatSearchInput()
            with Horizontal(id="prompt_row"):
                yield CommandPrompt(placeholder="Ask Selene…", widget_id="prompt")
        yield Static(format_command_footer(list(self.BINDINGS)), id="command_footer")

    def _append(
        self,
        text: str,
        role: str,
        *,
        align_left: bool | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        rate: float = 0.0,
        elapsed_seconds: float = 0.0,
        work_tokens: int = 0,
        timestamp: str = "",
    ) -> MessageBubble:
        transcript = self.query_one("#transcript", VerticalScroll)
        bubble = MessageBubble(text, role=role)
        row = MessageRow(bubble, role=role, align_left=align_left)
        row.prompt_tokens = prompt_tokens
        row.completion_tokens = completion_tokens
        row.work_tokens = work_tokens
        if role == "user":
            row.set_timestamp(message_timestamp_label(timestamp))
        row.set_usage(
            format_token_usage(
                prompt_tokens,
                completion_tokens,
                rate,
                elapsed_seconds,
                work_tokens,
            )
        )
        transcript.mount(row)
        transcript.scroll_end(animate=False)
        return bubble

    def _set_bubble_usage(
        self,
        bubble: MessageBubble,
        prompt_tokens: int,
        completion_tokens: int,
        rate: float = 0.0,
        elapsed_seconds: float = 0.0,
    ) -> None:
        row = bubble.parent
        label = format_token_usage(
            prompt_tokens,
            completion_tokens,
            rate,
            elapsed_seconds,
        )
        if isinstance(row, Horizontal) and isinstance(row.parent, MessageRow):
            row.parent.prompt_tokens = prompt_tokens
            row.parent.completion_tokens = completion_tokens
            row.parent.set_usage(label)
        elif isinstance(row, MessageRow):
            row.prompt_tokens = prompt_tokens
            row.completion_tokens = completion_tokens
            row.set_usage(label)

    def _show_waiting(self, frame: str) -> None:
        with contextlib.suppress(RuntimeError):
            self.call_from_thread(self._write_waiting_frame, frame)

    def _write_waiting_frame(self, frame: str) -> None:
        if self._reply_bubble is not None and not self._reply_text:
            self._reply_bubble.set_text(frame)

    def _reveal_character(self, character: str) -> None:
        with contextlib.suppress(RuntimeError):
            self.call_from_thread(self._write_reply_character, character)

    async def action_quit(self) -> None:
        self._response_cancelled = True
        self.workers.cancel_group(self, "agent")
        self._discard_in_progress_reply()
        self._drop_unsaved_current_session()
        self.exit()

    def _write_reply_character(self, character: str) -> None:
        if self._reply_bubble is not None:
            self._reply_text += character
            self._reply_bubble.set_text(self._reply_text)
            self.query_one("#transcript", VerticalScroll).scroll_end(animate=False)

    def _discard_in_progress_reply(self) -> None:
        bubble = self._reply_bubble
        parent = None if bubble is None else bubble.parent
        if isinstance(parent, Horizontal) and isinstance(parent.parent, MessageRow):
            parent.parent.remove()
        elif isinstance(parent, MessageRow):
            parent.remove()
        self._reply_bubble = None
        self._reply_text = ""

    def submit_user_text(self, text: str) -> None:
        self._response_cancelled = False
        self._discard_in_progress_reply()
        self._append(text, "user")
        self._reply_text = ""
        self._reply_bubble = self._append("", "assistant")
        create_chat_session_index(self._current_session_path.name, text)
        self._refresh_session_dropdown()
        self.run_worker(
            lambda: self._run_agent_turn(text),
            name="agent_turn",
            group="agent",
            exclusive=True,
            thread=True,
            exit_on_error=False,
        )

    def _clear_transcript(self) -> None:
        transcript = self.query_one("#transcript", VerticalScroll)
        transcript.remove_children()

    def action_new_chat(self) -> None:
        self.workers.cancel_group(self, "agent")
        self._drop_unsaved_current_session()
        self._reset_to_new_session()
        self.query_one("#prompt", CommandPrompt).focus()

    def action_show_sessions(self) -> None:
        select = self.query_one("#session_select", Select)
        if select.expanded:
            select.expanded = False
            self.query_one("#prompt", CommandPrompt).focus()
        else:
            select.focus()
            select.expanded = True

    def action_show_thinking_mode(self) -> None:
        select = self.query_one("#thinking_select", Select)
        if select.expanded:
            select.expanded = False
            self.query_one("#prompt", CommandPrompt).focus()
        else:
            select.focus()
            select.expanded = True

    def action_delete_session(self) -> None:
        self._delete_selected_session()
        self.query_one("#prompt", CommandPrompt).focus()

    def action_cancel_response(self) -> None:
        self._response_cancelled = True
        self.workers.cancel_group(self, "agent")
        self._discard_in_progress_reply()
        self._drop_unsaved_current_session()

    def action_show_debug_memory(self) -> None:
        if isinstance(self.screen, DebugMemoryScreen):
            self.pop_screen()
        else:
            self.push_screen(DebugMemoryScreen(format_memory_debug(self.chat.memory)))

    def action_toggle_chat_search(self) -> None:
        search_row = self.query_one(f"#{CHAT_SEARCH_ROW_ID}")
        search = self.query_one(f"#{CHAT_SEARCH_INPUT_ID}", ChatSearchInput)
        if search_row.display:
            search_row.display = False
            self._clear_chat_search_hits()
            self.query_one("#prompt", CommandPrompt).focus()
        else:
            search_row.display = True
            search.focus()
            self._apply_chat_search(search.value)

    def _clear_chat_search_hits(self) -> None:
        for row in self.query(MessageRow):
            row.remove_class(CHAT_SEARCH_HIT_CLASS)
        self._chat_search_matches = []
        self._chat_search_index = 0

    def _apply_chat_search(self, query: str, *, advance: bool = False) -> None:
        rows = list(self.query(MessageRow))
        matches = matching_row_indexes(
            [visible_widget_text(row) for row in rows],
            query,
        )
        for row in rows:
            row.remove_class(CHAT_SEARCH_HIT_CLASS)
        if matches:
            if advance and matches == self._chat_search_matches:
                self._chat_search_index = (self._chat_search_index + 1) % len(matches)
            else:
                self._chat_search_index = 0
            self._chat_search_matches = matches
            row = rows[matches[self._chat_search_index]]
            row.add_class(CHAT_SEARCH_HIT_CLASS)
            row.scroll_visible(animate=False)
        else:
            self._chat_search_matches = []
            self._chat_search_index = 0

    @on(Input.Changed, f"#{CHAT_SEARCH_INPUT_ID}")
    def _on_chat_search_changed(self, event: Input.Changed) -> None:
        self._apply_chat_search(event.value)

    @on(Input.Submitted, f"#{CHAT_SEARCH_INPUT_ID}")
    def _on_chat_search_submitted(self, event: Input.Submitted) -> None:
        self._apply_chat_search(event.value, advance=True)

    def action_show_user_context(self) -> None:
        if isinstance(self.screen, UserContextScreen):
            self.pop_screen()
        else:
            filename = self._current_session_path.name
            global_value = get_config().GLOBAL_USER_CONTEXT
            self.push_screen(
                UserContextScreen(
                    load_session_user_context(filename),
                    global_text="" if global_value is None else global_value,
                    session_filename=filename,
                )
            )

    def _drop_unsaved_current_session(self) -> None:
        if not self._current_session_path.is_file():
            delete_chat_session(self._current_session_path.name)
            self._refresh_session_dropdown()

    def _delete_selected_session(self) -> None:
        selected = self.query_one("#session_select", Select).value
        if selected:
            filename = str(selected)
            deleting_current = self._current_session_path.name == filename
            delete_chat_session(filename)
            if deleting_current:
                self.workers.cancel_group(self, "agent")
                self._reset_to_new_session()
            else:
                self._refresh_session_dropdown()

    def _reset_to_new_session(self) -> None:
        self.memory = MEMORY()
        self.chat.memory = self.memory
        self._current_session_path = new_chat_session_path()
        self.chat.agent = self._make_agent()
        self._reply_bubble = None
        self._reply_text = ""
        self._clear_transcript()
        prompt = self.query_one("#prompt", CommandPrompt)
        prompt.text = ""
        self._refresh_session_dropdown()

    def _rebuild_transcript_from_memory(self) -> None:
        self._clear_transcript()
        usages: list[tuple[int, int]] = []
        for event in self.chat.memory.get_events():
            if event.get("type") == "emit" and event.get("kind") == "usage":
                payload = event.get("payload")
                usages.append(
                    (
                        usage_token_count(payload, "prompt_tokens"),
                        usage_token_count(payload, "completion_tokens"),
                    )
                )
            elif event.get("type") == "msg":
                role = event.get("role")
                content = str(event.get("content") or "")
                if role == "user":
                    self._append(
                        content,
                        "user",
                        timestamp=str(event.get("dt_utc") or ""),
                    )
                    usages = []
                elif role == "assistant" and content.strip():
                    prompt_tokens, completion_tokens, work_tokens = turn_usage_counts(usages)
                    self._append(
                        content,
                        "assistant",
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        work_tokens=work_tokens,
                    )
                    usages = []

    def _last_turn_usage_counts(self) -> tuple[int, int, int]:
        usages: list[tuple[int, int]] = []
        counts = (0, 0, 0)
        for event in self.chat.memory.get_events():
            if event.get("type") == "emit" and event.get("kind") == "usage":
                payload = event.get("payload")
                usages.append(
                    (
                        usage_token_count(payload, "prompt_tokens"),
                        usage_token_count(payload, "completion_tokens"),
                    )
                )
            elif event.get("type") == "msg":
                role = event.get("role")
                content = str(event.get("content") or "")
                if role == "user":
                    usages = []
                elif role == "assistant" and content.strip():
                    counts = turn_usage_counts(usages)
                    usages = []
        return counts

    def _assistant_row_for_bubble(self, bubble: MessageBubble) -> MessageRow | None:
        row: MessageRow | None = None
        parent = bubble.parent
        if isinstance(parent, Horizontal) and isinstance(parent.parent, MessageRow):
            row = parent.parent
        elif isinstance(parent, MessageRow):
            row = parent
        return row

    def _finalize_successful_reply(self, response: str) -> None:
        bubble = self._reply_bubble
        text = response if response else self._reply_text
        if bubble is not None and text:
            if bubble.text != text:
                bubble.set_text(text)
            row = self._assistant_row_for_bubble(bubble)
            if row is not None:
                prompt_tokens, completion_tokens, work_tokens = self._last_turn_usage_counts()
                row.prompt_tokens = prompt_tokens
                row.completion_tokens = completion_tokens
                row.work_tokens = work_tokens
                row.set_usage(
                    format_token_usage(
                        prompt_tokens,
                        completion_tokens,
                        self._turn_tokens_per_second,
                        self._turn_elapsed_seconds,
                        work_tokens,
                    )
                )
        self._reply_bubble = None
        self._reply_text = ""

    def _autosave_current_session(self) -> None:
        self.chat.memory.to_json(str(self._current_session_path))
        self._refresh_session_dropdown()

    def _load_session_file(self, filename: str) -> None:
        load_path = resolve_chat_session_path(filename)
        if load_path.exists():
            self.workers.cancel_group(self, "agent")
            if filename != self._current_session_path.name:
                self._drop_unsaved_current_session()
            loaded = MEMORY.from_json(str(load_path))
            self.memory = loaded
            self.chat.memory = self.memory
            self._current_session_path = load_path
            self._rebuild_transcript_from_memory()
            self.query_one("#transcript", VerticalScroll).scroll_end(animate=False)
            self._refresh_session_dropdown()
        else:
            delete_chat_session(filename)
            self._append(
                f"Session file not found (it may have been removed): {filename}",
                "error",
            )
            self._refresh_session_dropdown()
            self.query_one("#transcript", VerticalScroll).scroll_end(animate=True)

    def _sync_thinking_select(self) -> None:
        select = self.query_one("#thinking_select", Select)
        select.value = thinking_select_value(read_config().OLLAMA_MODEL_REASONING_EFFORT)

    def _agent_group_running(self) -> bool:
        running = False
        for worker in self.workers:
            if worker.group == "agent" and not worker.is_finished:
                running = True
        return running

    def _rebuild_chat_agent(self) -> None:
        if self._agent_group_running():
            self._pending_agent_rebuild = True
        else:
            self.chat.agent = self._make_agent()
            self._pending_agent_rebuild = False

    def _apply_thinking_selection(self, value: str) -> None:
        current = read_config().OLLAMA_MODEL_REASONING_EFFORT
        mapped = None if value == THINKING_DEFAULT_VALUE else value
        if mapped != current:
            if value == THINKING_DEFAULT_VALUE:
                unset_config_value("OLLAMA_MODEL_REASONING_EFFORT")
            else:
                set_config_value("OLLAMA_MODEL_REASONING_EFFORT", value)
            get_config.cache_clear()
            self._rebuild_chat_agent()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "session_select" and event.value is not Select.NULL:
            filename = str(event.value)
            if filename != self._current_session_path.name:
                self._load_session_file(filename)
        elif (
            event.select.id == "thinking_select"
            and self._thinking_select_ready
            and event.value is not Select.NULL
        ):
            self._apply_thinking_selection(str(event.value))

    def _refresh_session_dropdown(self) -> None:
        select = self.query_one("#session_select", Select)
        sessions = list_chat_sessions_index()
        options = []
        for session in sessions:
            display_name = Path(session.filename).stem
            first_prompt = session.first_prompt
            if len(first_prompt) > FIRST_PROMPT_PREVIEW_LEN:
                prompt_preview = f"{first_prompt[:FIRST_PROMPT_PREVIEW_LEN]}..."
            else:
                prompt_preview = first_prompt
            label = f'{display_name} - "{prompt_preview}"'
            options.append((label, session.filename))
        select.set_options(options)
        if sessions:
            current_name = self._current_session_path.name
            available_names = {session.filename for session in sessions}
            if current_name in available_names:
                select.value = current_name
            else:
                select.clear()
        else:
            select.clear()

    def on_worker_state_changed(self, event: object) -> None:
        worker = getattr(event, "worker", None)
        if worker is not None and getattr(worker, "name", None) == "agent_turn":
            state = worker.state
            if self._response_cancelled and state in {
                WorkerState.SUCCESS,
                WorkerState.ERROR,
                WorkerState.CANCELLED,
            }:
                self._response_cancelled = False
                self._discard_in_progress_reply()
            elif state == WorkerState.SUCCESS:
                raw = worker.result
                response = raw.strip() if isinstance(raw, str) else ""
                if response or self._reply_text:
                    self._finalize_successful_reply(response)
                else:
                    self._discard_in_progress_reply()
                self.query_one("#transcript", VerticalScroll).scroll_end(animate=True)
                self._autosave_current_session()
            elif state == WorkerState.ERROR:
                self._discard_in_progress_reply()
                self._append(f"Error: {worker.error!r}", "error")
                self.query_one("#transcript", VerticalScroll).scroll_end(animate=True)
                self._autosave_current_session()
            if self._pending_agent_rebuild and not self._agent_group_running():
                self._rebuild_chat_agent()


def start_chat() -> None:
    ChatApp(watch_css=False).run()
