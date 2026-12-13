from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from email.headerregistry import Address


class DeskError(Exception):
    """A message suitable for displaying without exposing service credentials."""


@dataclass(frozen=True)
class Action:
    kind: str
    fields: dict[str, str]
    reason: str


HELP = """note Write the release checklist
notes
remind 2030-04-02T09:00+02:00 | Check the release checklist
reminders
book 2030-04-02T10:00+02:00 | 30 | Review the release checklist
calendar
draft reader@example.org | Review | The checklist is ready.
inbox
search Python packaging guide"""


def dated(value: str) -> str:
    try:
        result = datetime.fromisoformat(value)
    except ValueError as exc:
        raise DeskError("Use an ISO date and time, including a UTC offset.") from exc
    if result.tzinfo is None:
        raise DeskError("Include a UTC offset, for example +02:00.")
    return result.isoformat()


def parse(text: str) -> Action:
    text = text.strip()
    if not text or len(text) > 4000 or "\x00" in text:
        raise DeskError("Enter between 1 and 4,000 characters.")
    kind, _, args = text.partition(" ")
    kind, args = kind.lower(), args.strip()
    if kind in {"notes", "reminders", "calendar", "inbox"} and not args:
        return Action(kind, {}, f"You asked to read {kind}.")
    if kind in {"note", "search"} and args:
        return Action(
            kind,
            {"text": args},
            "Save your words locally."
            if kind == "note"
            else "Send this exact query to your configured search service.",
        )
    if kind in {"book", "draft", "remind"}:
        parts = [s.strip() for s in args.split("|", 1 if kind == "remind" else 2)]
        if len(parts) != (2 if kind == "remind" else 3) or not all(parts):
            raise DeskError(f"Check the {kind} example in the command guide.")
        if kind == "remind":
            return Action(
                kind,
                {"when": dated(parts[0]), "text": parts[1]},
                "Keep a dated reminder on this device.",
            )
        if kind == "book":
            if (
                not re.fullmatch(r"[0-9]{1,4}", parts[1])
                or not 1 <= int(parts[1]) <= 1440
            ):
                raise DeskError("Duration must be between 1 and 1,440 minutes.")
            return Action(
                kind,
                {"when": dated(parts[0]), "minutes": parts[1], "title": parts[2]},
                "Create one calendar event at the time you specified.",
            )
        recipient, subject, body = parts
        if any(c in recipient + subject for c in "\r\n"):
            raise DeskError("Recipient and subject must each fit on one line.")
        try:
            address = Address(addr_spec=recipient)
        except ValueError as exc:
            raise DeskError("Enter one valid recipient address.") from exc
        if not address.domain:
            raise DeskError("Include a domain in the recipient address.")
        return Action(
            kind,
            {"to": address.addr_spec, "subject": subject, "body": body},
            "Prepare an email draft for review; there is no send tool.",
        )
    raise DeskError(
        "Unknown command. Use the command guide, or enable natural-language planning."
    )
