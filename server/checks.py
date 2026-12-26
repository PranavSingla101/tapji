"""Goes over the brain's suggestion before the parent hears it. Plain code, so it always applies."""

import re

import safety

SCRIPTS = {
    "hi-IN": "\u0900-\u097f", "mr-IN": "\u0900-\u097f", "bn-IN": "\u0980-\u09ff", "pa-IN": "\u0a00-\u0a7f",
    "gu-IN": "\u0a80-\u0aff", "od-IN": "\u0b00-\u0b7f", "ta-IN": "\u0b80-\u0bff", "te-IN": "\u0c00-\u0c7f",
    "kn-IN": "\u0c80-\u0cff", "ml-IN": "\u0d00-\u0d7f",
}
BLAME = re.compile(r"ग़?लत|गलती|ਗਲਤ|ਗ਼ਲਤ|\bwrong\b|\bmistake\b", re.I)
SECRET = re.compile(r"\bupi pin\b|\bcvv\b|\bcard number\b|\bnet ?banking\b", re.I)
RISKY = re.compile(
    r"\b(delete|remove|uninstall|erase|reset|format|clear|buy|pay|purchase|subscribe|order|block|deactivate|"
    r"sign out|log ?out|turn off|disable)\b", re.I)


WRITING = re.compile(r"^(type|write|enter|search|text message|rcs message|message$|संदेश)", re.I)


class Refused(Exception):
    """Why a suggestion can't be used, in words the brain can act on."""


def asks_for_money_details(items: list[dict]) -> bool:
    """A page with a box for a UPI PIN or card number. TapJi goes no further."""
    return any(i["type"] == "box" and SECRET.search(i["label"]) for i in items)


def find(items: list[dict], idea: dict) -> dict:
    """The thing on screen it means. The number and the name have to agree."""
    usable = [i for i in items if i["clickable"] or i["type"] in ("slider", "words")]
    name = idea["name"].lower()
    chosen = next((i for i in usable if i["id"] == idea["id"]), None)
    if chosen and (not name or chosen["label"].lower() == name):
        return chosen
    named = [i for i in usable if i["label"].lower() == name] if name else []
    if named:
        return named[0]
    if any(i["id"] == idea["id"] for i in items):
        raise Refused(f"number {idea['id']} is only text and can't be pressed.")
    raise Refused(f"there is no \"{idea['name'] or idea['id']}\" on this screen to press.")


def step(idea: dict, screen, items: list[dict], tried) -> tuple[dict | None, dict | None]:
    """Checks a suggestion against the real screen. Returns the thing to press, or the button to slide to."""
    action = idea["action"]
    target = passed = None
    if action in ("point", "type"):
        if action == "type" and idea["id"] is None and not any(is_writing_box(i) for i in items):
            return None, None  # nothing to point at, but the words alone still help
        target = find(items, idea)
        if tried(action, target) >= 2:
            raise Refused(f"they already did \"{target['label']}\" here twice and it didn't help.")
    elif action in ("scroll_down", "scroll_up"):
        if screen.home and idea["missing_app"]:
            raise Refused("that app isn't on this phone, so looking for it won't help. Tell them.")
        down = action == "scroll_down"
        if not (screen.can_scroll_down if down else screen.can_scroll_up):
            raise Refused(f"this page can't slide any further {'down' if down else 'up'}.")
        passed = next((p for p in screen.passed if p.label.lower() == idea["name"].lower()
                       and p.where == ("below" if down else "above")), None) if idea["name"] else None
    elif action == "home" and screen.home:
        raise Refused("they are already on the home screen.")
    if action in ("back", "home") and tried(action, None) >= 3:
        raise Refused(f"they were already told to go {action} from here.")
    return target, passed


def good_words(say: str, language: str, action: str, items: list[dict], target: dict | None) -> bool:
    """Whether these words can be spoken as they are. If not, a hand-written line is used."""
    if not say or BLAME.search(say) or len(say) > (240 if action in ("answer", "done") else 130):
        return False
    if target and target["label"] in say and not sayable(target["label"]):
        return False
    script = SCRIPTS.get(language)
    if script:
        # Button names stay in English, so leave those out before looking at the letters.
        rest = say
        for label in sorted((i["label"] for i in items), key=len, reverse=True):
            rest = re.sub(re.escape(label), " ", rest, flags=re.I) if len(label) > 1 else rest
        own, english = len(re.findall(f"[{script}]", rest)), len(re.findall(r"[A-Za-z]", rest))
        if own < 4 or english > own:
            return False
    if target and action == "point":  # never say "press Battery" while the finger is on Display
        name = target["label"].lower()
        for other in {i["label"].lower() for i in items if i["clickable"] and len(i["label"]) > 2} - {name}:
            if other not in name and re.search(rf"\bpress {re.escape(other)}\b|{re.escape(other)}\W*(?:पर|को|ਨੂੰ|'ਤੇ)?\W*(?:दबा|ਦਬਾ)", say, re.I):
                return False
    return True


def sayable(label: str) -> bool:
    """A button marked only with a sign, such as ⌫, has no name to say aloud."""
    return any(c.isalnum() for c in label)


def is_writing_box(target: dict) -> bool:
    return target["type"] == "box" or target["type"] == "words" and bool(WRITING.search(target["label"]))


def is_risky(target: dict) -> bool:
    return bool(RISKY.search(target["label"]))


def is_money_app(target: dict, home: bool) -> bool:
    return home and target["label"].strip().lower() in safety.MONEY_APPS
