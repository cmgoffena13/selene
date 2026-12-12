import datetime
from pathlib import Path


def agents_root() -> Path:
    return Path(__file__).resolve().parent


def inject_system_prompt_placeholders(
    template: str,
    *,
    iteration_count: int | None = None,
    max_iterations: int | None = None,
) -> str:
    current_date = datetime.datetime.now(datetime.UTC).astimezone().strftime("%A, %B %d, %Y")
    result = template.replace("{{current_date}}", current_date)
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
