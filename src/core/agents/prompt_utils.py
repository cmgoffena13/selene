import datetime
import platform
from pathlib import Path

TRAINING_DATA_CUTOFF_DATE = "2025-01-01"
OPERATING_SYSTEM_LABELS = {
    "Windows": "Windows",
    "Darwin": "MacOS",
    "Linux": "Linux",
}


def agents_root() -> Path:
    return Path(__file__).resolve().parent


def inject_system_prompt_placeholders(
    template: str,
    *,
    iteration_count: int | None = None,
    max_iterations: int | None = None,
) -> str:
    now = datetime.datetime.now(datetime.UTC).astimezone()
    date_format = "%A, %B %d, %Y"
    current_date = now.strftime(date_format)
    cutoff = datetime.date.fromisoformat(TRAINING_DATA_CUTOFF_DATE)
    days_since_training = str((now.date() - cutoff).days)
    operating_system = OPERATING_SYSTEM_LABELS.get(platform.system(), "Linux")
    result = (
        template.replace("{{current_date}}", current_date)
        .replace("{{cutoff_date}}", cutoff.strftime(date_format))
        .replace("{{days_since_training}}", days_since_training)
        .replace("{{operating_system}}", operating_system)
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
