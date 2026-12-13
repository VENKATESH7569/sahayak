import ipaddress
import os
from urllib.parse import urlsplit

from .actions import HELP, Action, DeskError, parse


def plan(text: str) -> Action:
    if not text.strip() or len(text) > 4000:
        raise DeskError("Enter between 1 and 4,000 characters.")
    model = os.getenv("SAHAYAK_MODEL", "ollama_chat/llama3.2")
    options = {}
    if model.startswith(("ollama/", "ollama_chat/")):
        base = os.getenv("SAHAYAK_OLLAMA_URL", "http://127.0.0.1:11434")
        url = urlsplit(base)
        if url.hostname != "localhost":
            try:
                local = ipaddress.ip_address(url.hostname or "").is_loopback
            except ValueError:
                local = False
        else:
            local = True
        if (
            not local
            or url.scheme not in {"http", "https"}
            or url.username
            or url.password
        ):
            raise DeskError("The local planner requires a loopback Ollama URL.")
        options["api_base"] = base
    elif os.getenv("SAHAYAK_ALLOW_HOSTED_MODEL", "").lower() != "true":
        raise DeskError("Hosted planning requires SAHAYAK_ALLOW_HOSTED_MODEL=true.")
    try:
        from litellm import completion, exceptions
    except ModuleNotFoundError as exc:
        raise DeskError(
            "Restart with uv run --extra model streamlit run app.py."
        ) from exc
    try:
        response = completion(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "Translate into ONE command using the examples below. "
                    "Never invent recipients or times. Return only the command, or UNSUPPORTED.\n"
                    + HELP,
                },
                {"role": "user", "content": text},
            ],
            timeout=30,
            num_retries=0,
            **options,
        )
    except (
        exceptions.APIError,
        exceptions.APIConnectionError,
        exceptions.AuthenticationError,
        exceptions.BadRequestError,
        exceptions.RateLimitError,
        exceptions.Timeout,
        exceptions.ServiceUnavailableError,
    ) as exc:
        raise DeskError(
            "Planner unavailable. Check model settings or use Command mode."
        ) from exc
    return parse(response.choices[0].message.content or "")
