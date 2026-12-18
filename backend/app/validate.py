"""Lesson checks shared by the admin editor and scripts/validate_lessons.py."""

import yaml

from .lessons import CARD_TYPES, GRADED, parse_lesson
from .location import unknown_placeholders

HINT_COUNT = 3


def check_structure(source: str, lid: str, unit_id: str) -> tuple[dict | None, list[str]]:
    """Parse a lesson without running any code. Returns (lesson or None, problems)."""
    try:
        raw = yaml.safe_load(source)
    except yaml.YAMLError as e:
        return None, [f"The YAML can't be read: {e}"]
    if not isinstance(raw, dict):
        return None, ["A lesson must be a set of fields such as title and cards."]
    problems = []
    if not isinstance(raw.get("title"), str) or not raw["title"].strip():
        problems.append("The lesson needs a title.")
    if raw.get("kind", "lesson") not in ("lesson", "project", "capstone"):
        problems.append(f"Unknown kind {raw['kind']!r}.")
    if not isinstance(raw.get("optional", False), bool):
        problems.append("optional must be true or false.")
    cards = raw.get("cards")
    if not isinstance(cards, list) or not cards:
        return None, [*problems, "The lesson needs at least one card."]

    seen = set()
    for number, card in enumerate(cards, 1):
        if not isinstance(card, dict):
            problems.append(f"Card {number}: must be a set of fields.")
            continue
        where = f"Card {number} ({card.get('title') or card.get('type') or 'untitled'})"
        problems += [f"{where}: {p}" for p in _card_problems(card)]
        card_id = card.get("id")
        if isinstance(card_id, str) and card_id in seen:
            problems.append(f"{where}: the id {card_id!r} is already used in this lesson.")
        seen.add(card_id if isinstance(card_id, str) else None)
    if not any(isinstance(c, dict) and c.get("type") in GRADED - {"challenge"} for c in cards):
        problems.append("The lesson needs at least one graded card that isn't a bonus challenge.")
    for name in sorted(set(unknown_placeholders(source))):
        problems.append(f"Unknown placeholder {name}.")
    if problems:
        return None, problems
    return parse_lesson(source, lid, unit_id), []


def _card_problems(card: dict) -> list[str]:
    problems = []
    kind = card.get("type")
    if kind not in CARD_TYPES:
        return [f"unknown type {kind!r}. Use one of: {', '.join(sorted(CARD_TYPES))}."]
    if not isinstance(card.get("id"), str) or not card["id"].strip():
        problems.append("needs an id, such as `id: c7`. Never reuse or change one: progress is saved under it.")
    for field in ("title", "body", "code", "starter", "solution", "explain"):
        if field in card and not isinstance(card[field], str):
            problems.append(f"{field} must be text. Quote it, or use a | block.")
    if kind == "predict":
        choices, answer = card.get("choices"), card.get("answer")
        if not isinstance(choices, list) or len(choices) < 2 or not all(isinstance(c, str) for c in choices):
            problems.append("needs at least two choices, all quoted as text.")
        elif not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < len(choices):
            problems.append(f"answer must be the position of the right choice, 0 to {len(choices) - 1}.")
    elif kind in GRADED:
        if not card.get("solution"):
            problems.append("needs a solution.")
        hints = card.get("hints") or []
        if not isinstance(hints, list) or len(hints) != HINT_COUNT:
            problems.append(f"needs exactly {HINT_COUNT} hints.")
        elif not all(isinstance(h, str) for h in hints):
            problems.append("every hint must be text. Quote hints that contain a colon.")
        tests = card.get("tests")
        if not isinstance(tests, list) or not tests or not all(
                isinstance(t, dict) and isinstance(t.get("check"), str) for t in tests):
            problems.append("needs tests, each with a check.")
    return problems


def passed(result: dict) -> bool:
    return result.get("error") is None and all(t["passed"] for t in result.get("tests", []))


async def check_code(lesson: dict, run) -> list[str]:
    """Run the lesson's code. `run(code, tests, as_module)` must return a harness result."""
    problems = []
    for card in lesson["cards"]:
        where = f"Card {card['index'] + 1} ({card.get('title') or card['type']})"
        if card["type"] in ("concept", "predict") and card.get("code"):
            result = await run(card["code"], [], False)
            if result.get("error") and card["type"] == "concept":
                problems.append(f"{where}: the example fails with {_message(result)}")
        elif card["type"] in GRADED - {"predict"}:
            tests, as_module = card["tests"], bool(card.get("as_module"))
            result = await run(card["solution"], tests, as_module)
            if not passed(result):
                problems.append(f"{where}: the solution doesn't pass. {_message(result)}")
            if card.get("starter") and passed(await run(card["starter"], tests, as_module)):
                problems.append(f"{where}: the starter code already passes, so there's nothing to solve.")
    return problems


def _message(result: dict) -> str:
    if result.get("error"):
        return f"{result['error'].get('type')}: {result['error'].get('message')}"
    failed = [f"{t['name'] or 'unnamed test'}: {t['message']}" for t in result.get("tests", []) if not t["passed"]]
    return "; ".join(failed)
