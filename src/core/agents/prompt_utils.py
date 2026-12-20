import datetime
import platform
from pathlib import Path

TRAINING_DATA_CUTOFF_DATE = "2025-01-01"
OPERATING_SYSTEM_LABELS = {
    "Windows": "Windows",
    "Darwin": "MacOS",
    "Linux": "Linux",
}
GLOBAL_USER_CONTEXT_TITLE = "Global Context Provided By User"
LOCAL_USER_CONTEXT_TITLE = "Chat Context Provided By User"


def agents_root() -> Path:
    return Path(__file__).resolve().parent


def _inject_context_placeholder(
    template: str,
    *,
    placeholder: str,
    title: str,
    value: str | None,
) -> str:
    result = template
    if value is not None:
        context_text = value.strip()
        token = "{{" + placeholder + "}}"
        sandwich = f"\n\n{token}\n\n"
        if sandwich in result:
            context_block = f"\n\n## {title}\n{context_text}\n\n" if context_text else "\n\n"
            result = result.replace(sandwich, context_block)
        else:
            context_block = f"## {title}\n{context_text}" if context_text else ""
            result = result.replace(token, context_block)
    return result


def inject_system_prompt_placeholders(
    template: str,
    *,
    iteration_count: int | None = None,
    max_iterations: int | None = None,
    global_user_context: str | None = None,
    local_user_context: str | None = None,
) -> str:
    now = datetime.datetime.now(datetime.UTC).astimezone()
    date_format = "%A, %B %d, %Y"
    current_date = now.strftime(date_format)
    cutoff = datetime.date.fromisoformat(TRAINING_DATA_CUTOFF_DATE)
    days_since_training = str((now.date() - cutoff).days)
    operating_system = OPERATING_SYSTEM_LABELS.get(platform.system(), "Linux")
    current_directory = str(Path.cwd())
    result = (
        template.replace("{{current_date}}", current_date)
        .replace("{{cutoff_date}}", cutoff.strftime(date_format))
        .replace("{{days_since_training}}", days_since_training)
        .replace("{{operating_system}}", operating_system)
        .replace("{{current_directory}}", current_directory)
    )
    result = _inject_context_placeholder(
        result,
        placeholder="global_user_context",
        title=GLOBAL_USER_CONTEXT_TITLE,
        value=global_user_context,
    )
    result = _inject_context_placeholder(
        result,
        placeholder="local_user_context",
        title=LOCAL_USER_CONTEXT_TITLE,
        value=local_user_context,
    )
    if iteration_count is not None:
        label = (
            "FINAL"
            if max_iterations is not None and iteration_count >= max_iterations
            else str(iteration_count)
        )
        result = result.replace("{{iteration_count}}", label)
    return result


def load_agent_prompt(agent_name: str) -> str:
    path = agents_root() / agent_name / "prompt.md"
    if not path.is_file():
        raise FileNotFoundError(f"Missing agent prompt: {path}")
    system_prompt = path.read_text(encoding="utf-8")
    return inject_system_prompt_placeholders(system_prompt)
