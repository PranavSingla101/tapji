"""TapJi server. The phone sends what's on screen; this replies with one step.

brain.py thinks, checks.py checks, and this file keeps track of the task.
"""

import asyncio
import logging
import os
import re
from collections import Counter, OrderedDict
from dataclasses import dataclass, field

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, ValidationError

import brain
import checks
import safety
import sarvam
from lines import LANGUAGES, LINES, line

load_dotenv()
log = logging.getLogger("tapji")
app = FastAPI(title="TapJi")

MAX_STEPS = 25
TRIES = 3  # chances the brain gets to suggest something usable
MAX_SESSIONS = 200
MAX_AUDIO = 3_000_000
DRIFTS = {"battery", "free space", "internet"}  # facts that change without anyone touching them
CLOCK = re.compile(r"\d{1,2}(:\d{2})+")

VERDICTS = {
    "likely_scam": "Shows clear signs of a scam: threats, urgency, prizes, strange links or "
                   "numbers, or asks for a code, PIN or money",
    "not_sure": "Has something unusual, but not enough to call it a scam",
    "no_warning_signs": "An ordinary message, such as family news, a reminder, an appointment or a "
                        "delivery update, with nothing asked for",
}
REASON = ("This message has already been judged a scam. In one short sentence, say only what the main warning sign in it is. "
          "No advice, and no numbers or links.")


class Item(BaseModel):
    id: int
    label: str = ""
    type: str = ""  # button, switch, slider, box, text, or words read from the picture
    x: int = 0  # the middle of it, from 0 to 1000
    y: int = 0
    clickable: bool = False
    password: bool = False
    checked: bool | None = None  # switches only
    visible: bool = True  # False if the label is only for screen readers


class Passed(BaseModel):
    """A button that scrolled by and isn't on screen now."""
    label: str
    type: str = "button"
    where: str  # "above" or "below"


class Phone(BaseModel):
    apps: list[str] = []
    now: dict[str, str] = {}  # settings, such as brightness: 78%


class Screen(BaseModel):
    package: str
    app: str = ""
    home: bool = False  # the launcher: home screen or app list
    can_scroll_down: bool = False
    can_scroll_up: bool = False
    # What the phone remembers of this list: its ends, and which way to any part that flew past unread.
    seen_top: bool = False
    seen_bottom: bool = False
    missed: str | None = None  # "above" or "below"
    items: list[Item] = []
    passed: list[Passed] = []
    secret: bool = False  # there's a password box, which the phone never reads
    hidden: bool = False  # Android keeps this page private, so only its name is known
    keyboard: bool = False  # it's up, and covers the bottom of the page
    happened: list[str] = []  # what they did since the last step
    phone: Phone = Phone()


class NextRequest(BaseModel):
    session: str
    screen: Screen


@dataclass
class Session:
    """What TapJi remembers about the task. Kept in memory only."""
    language: str = "hi-IN"
    goal: str = ""  # their own words, and what the brain took them to mean
    active: bool = False
    talk: list[dict] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)  # what was suggested, what they did, where it led
    left: str = ""  # the brain's own note of what remains
    labels: list[tuple] = field(default_factory=list)  # what was on the last screen
    facts: dict[str, str] = field(default_factory=dict)  # how the phone was set then
    setting: str = ""  # the setting this task is about, such as "text size"
    last: tuple | None = None  # the last step, and the screen it was given on
    tried: Counter = field(default_factory=Counter)  # steps that led back to the same screen
    seen: set = field(default_factory=set)  # screens this task has already been on
    asked: str = ""  # the risky word they've been asked about, such as "delete"
    agreed: set = field(default_factory=set)  # the risky words they've said yes to
    entering: bool = False  # they're partway through a number, a time or some words
    restarted: bool = False  # it has already started this task again from the home screen
    at_start: dict[str, str] = field(default_factory=dict)  # how the phone was set when they asked


sessions: OrderedDict[str, Session] = OrderedDict()


def get_session(key: str) -> Session:
    session = sessions.setdefault(key, Session())
    sessions.move_to_end(key)
    while len(sessions) > MAX_SESSIONS:
        sessions.popitem(last=False)
    return session


said: OrderedDict[tuple[str, str], None] = OrderedDict()  # the only things /speak will say


async def reply(s: Session, action: str, say: str, target: dict | None = None, then: str = "", **extra) -> dict:
    """Sent before the voice is ready, so the finger appears at once. The phone asks /speak for the sound."""
    for text in filter(None, (say, then)):
        said[(s.language, text)] = None
        asyncio.create_task(prepare_voice(text, s.language))
    while len(said) > 1000:
        said.popitem(last=False)
    if say:
        s.talk.append({"tapji": say})
    return {"action": action, "say": say, "then": then or None, "language": s.language,
            "target": {"id": target["id"], "label": target["label"]} if target else None, **extra}


async def prepare_voice(text: str, language: str) -> None:
    try:
        await sarvam.speak(text, language)
    except Exception:
        log.exception("Speech failed")


async def say_line(s: Session, key: str, label: str = "") -> str:
    """The hand-written line, or a translation of the English one."""
    text = line(s.language, key, label)
    if text:
        return text
    try:
        text = await sarvam.translate_line(LINES["en-IN"][key], s.language)
    except Exception:
        log.exception("Translation failed, using English")
        text = None
    return (text or LINES["en-IN"][key]).replace("{label}", label)


def blocked() -> dict:
    return {"action": "blocked", "say": None, "then": None, "language": None, "target": None}


def debug(*words) -> None:
    if os.environ.get("TAPJI_DEBUG"):  # off unless you ask for it: this shows what people said
        print(*words, flush=True)


def start(s: Session, goal: str, screen: Screen) -> None:
    s.goal, s.history, s.left, s.tried, s.at_start = goal, [], "", Counter(), screen.phone.now
    s.asked, s.agreed = "", set()
    s.setting, s.last, s.restarted, s.entering, s.seen = "", None, False, False, set()


def looks_like(items: list[dict]) -> frozenset:
    """What makes this screen this screen. Clocks don't count, nor do words read from the picture, which can be
    read differently each time, unless the picture is all there is."""
    solid = [i for i in items if i["type"] != "words"] or items
    return frozenset((i["type"], CLOCK.sub("", i["label"]), i["checked"]) for i in solid)


def step_key(items: list[dict], action: str, target: dict | None) -> tuple:
    """One step on one screen. Two buttons with the same name are different steps."""
    same = [i["id"] for i in items if target and i["label"] == target["label"]]
    return looks_like(items), action, target["label"] if target else "", same.index(target["id"]) if target else 0


def catch_up(s: Session, screen: Screen, items: list[dict], said: str = "") -> dict[str, str]:
    """Notes what they did after the last suggestion, and what changed because of it. Returns the settings that changed."""
    # The kind counts too: words being written and the same words once sent are different things.
    now = [(i["type"], i["label"] + {True: " (on)", False: " (off)"}.get(i["checked"], "")) for i in items]
    before, s.labels = s.labels, now
    was, s.facts = s.facts, screen.phone.now
    changed = {k: f"{was[k]}, now {v}" for k, v in s.facts.items() if k not in DRIFTS and was.get(k, v) != v}
    if not s.history or "they" in s.history[-1]:
        if screen.happened or changed:
            s.history.append({"they": screen.happened, **({"settings_changed": changed} if changed else {})})
        return changed
    last = s.history[-1]
    did = list(screen.happened)
    # Some apps don't report presses. If the button has gone, that's how we know.
    kind, _, name = last["told"].partition(" ")
    pressed = [what for what in did if what.startswith("pressed ") and what != "pressed something without a name"]
    if kind == "point" and name and name not in [i["label"] for i in items] and not pressed:
        did.append(f"pressed '{name}'")
    # Counted, because a new message can say the same as an old one.
    came, went = list((Counter(now) - Counter(before)).elements()), list((Counter(before) - Counter(now)).elements())
    waiting = bool(said) and not (did or came or went or changed)
    last["they"] = did or (["haven't done it yet"] if waiting else ["did something, not seen what"])
    if len(went) * 2 > len(before):
        last["then"] = "a different page opened"
    elif came or went:
        last["then"] = {"appeared": [label for _, label in came[:8]], "went_away": [label for _, label in went[:8]]}
    else:
        # Some buttons do their job without showing it, so a press isn't called a failure.
        quiet = "nothing on the page changed, but the press may still have worked" if kind == "point" and did else "nothing changed"
        last["then"] = "only a setting changed" if changed else quiet
    if changed:
        last["settings_changed"] = changed
    elif s.last and not waiting:
        # A wrong press says little about the step itself, so it only counts half.
        s.tried[s.last] += 0.5 if kind == "point" and pressed and not any(name in what for what in pressed) else 1
    s.last = None
    wrote = any(h.get("told", "").startswith("type") for h in s.history[-4:-1])
    if kind == "point" and wrote and any(checks.is_writing_box({"type": t, "label": label}) for t, label in came):
        last["meaning"] = "The writing box is empty again, because what they wrote has been sent."
    return changed


def what_is_known(s: Session, screen: Screen, items: list[dict], said: str) -> dict:
    """Everything the brain gets to go on."""
    now = screen.phone.now
    seen_all = screen.seen_top and screen.seen_bottom and not screen.missed
    return {
        "goal": s.goal if s.active else None,
        **({"finished_task": s.goal} if s.goal and not s.active else {}),
        "they_just_said": said or None,
        "conversation": s.talk[-9:-1] if said else s.talk[-8:],
        "what_happened": s.history[-12:] if s.active else [],
        "left_to_do_before": s.left or None if s.active else None,
        "screen_name": "Phone home screen" if screen.home else screen.app or screen.package,
        "password_box_here": screen.secret,
        **({"page_hidden": True} if screen.hidden else {}),
        **({"keyboard_open": True} if screen.keyboard else {}),
        "list": {
            "can_slide_down": screen.can_scroll_down, "can_slide_up": screen.can_scroll_up, "whole_list_seen": seen_all,
            "above": [p.label for p in screen.passed if p.where == "above"],
            "below": [p.label for p in screen.passed if p.where == "below"],
            **({"skipped_a_part": screen.missed} if screen.missed else {}),
        },
        "on_screen": brain.view(items),
        "phone_now": now,
        "phone_at_start": {k: v for k, v in s.at_start.items() if now.get(k) != v},
        "phone_apps": screen.phone.apps,
    }


async def guide(s: Session, screen: Screen, said: str = "") -> dict:
    """The loop: think, check, and think again if the suggestion doesn't hold up."""
    items = safety.clean_items([i.model_dump() for i in screen.items])
    if checks.asks_for_money_details(items):
        s.active = False
        return await reply(s, "stop", await say_line(s, "money_page"))
    changed = catch_up(s, screen, items, said)
    debug("SAW", s.history[-1:])
    # What they asked about has changed. Only they know whether it's enough, so stop pointing and ask.
    by_itself = s.setting == "brightness" and s.facts.get("automatic brightness") == "on"
    if s.setting in changed and not said and not by_itself:
        s.active = False
        return await reply(s, "check", await say_line(s, "check"))
    if len(s.history) >= MAX_STEPS and not said:
        s.active = False
        return await reply(s, "stop", await say_line(s, "lost"))

    problems = []
    # Back on a screen they've been on before means it isn't getting anywhere, so think harder. Partway through
    # entering a time or a number too: the quick answer tends to rub out what's there instead of finishing it.
    lost = not said and looks_like(items) in s.seen
    for _ in range(TRIES):
        try:
            idea = await brain.think(what_is_known(s, screen, items, said), s.language, problems, harder=lost or s.entering)
        except sarvam.Down:
            s.active = False
            return await reply(s, "stop", await say_line(s, "trouble"))
        debug("IDEA", idea)
        if idea and idea["action"] == "answer" and (not said or idea["new_goal"]) and not screen.hidden and not problems:
            problems.append("they need to be shown, not told. If the next thing to press is on this screen, point to it. If it really isn't, answer again.")
            continue
        if idea is None:
            problems.append("it wasn't readable JSON with one of the listed actions.")
            continue
        try:
            return await carry_out(s, screen, items, said, idea)
        except checks.Refused as refused:
            problems.append(str(refused))
            debug("REFUSED", refused)
    # Out of ideas here, so start again from the home screen, once. What failed is remembered, so it goes another way.
    if said and not s.active:
        start(s, said, screen)
    if not screen.home and not s.restarted:
        s.restarted = s.active = True
        s.history.append({"on": screen.app, "told": "home", "why": "nothing here worked, so find another way"})
        return await reply(s, "home", await say_line(s, "restart"))
    s.active = False
    return await reply(s, "stop", await say_line(s, "lost"))


async def carry_out(s: Session, screen: Screen, items: list[dict], said: str, idea: dict) -> dict:
    """Checks one suggestion and turns it into what the phone shows and says. Raises Refused if it won't do."""
    action = idea["action"]
    fresh = bool(said and (idea["new_goal"] or not s.goal))
    again = bool(said and not s.active)
    if action == "check_message" and not said:
        raise checks.Refused("nobody asked about a message.")
    if action != "check_message" and checks.vouches(idea["say"], items):
        raise checks.Refused("never say whether something is real or safe. If they're asking about a message, use check_message.")
    target, passed = checks.step(idea, screen, items, lambda a, t: 0 if fresh or again else s.tried[step_key(items, a, t)])
    if target and action == "point" and checks.is_writing_box(target):
        action = "type"  # so the phone knows to look out for the first letter
    ask_first = False
    risk = checks.risky_word(target) if target else ""
    if risk and (fresh or risk not in s.agreed):
        wanted = await they_asked_for(s, target, "" if fresh else s.goal, said, screen)
        if wanted is False:
            raise checks.Refused(f"\"{target['label']}\" could do something they didn't ask for.")
        ask_first = wanted is None

    # It holds up, so remember it.
    about = s.setting
    if fresh:
        start(s, f"{said} ({idea['new_goal']})" if idea["new_goal"] else said, screen)
    elif again and action not in ("answer", "done"):  # picking up a finished task again
        start(s, f"{s.goal}. Now: {said}", screen)
        s.setting = about
    if idea["setting"] in screen.phone.now and (fresh or not s.setting):
        s.setting = idea["setting"]
    s.seen.add(looks_like(items))
    s.entering = idea["unfinished"]
    if action == "check_message":
        s.active = False
        return await check_message(s, items)
    if action == "done" and not said and not any("meaning" in step for step in s.history):
        s.active = False  # nothing proves it, so ask
        return await reply(s, "check", await say_line(s, "finished"))
    if risk and not ask_first:
        s.agreed.add(risk)  # Android often asks "Delete?" once more
    label = target["label"] if target else passed.label if passed else ""
    if ask_first:
        s.active, s.asked = True, risk
        return await reply(s, "answer", await say_line(s, "really", label))
    s.left = idea["left_to_do"]
    if action not in ("answer", "done"):
        if action != "type":  # opening the keyboard changes the page, so this step often comes up again
            s.last = step_key(items, action, target)
        s.history.append({"on": idea["screen"] or screen.app, "told": f"{action} {label}".strip()})
    s.active = action != "done" and (action != "answer" or s.active)

    async def words(key: str, name: str = "") -> str:
        """The brain's own words if they're fit to say, otherwise a written line."""
        if checks.good_words(idea["say"], s.language, action, items, target):
            return idea["say"]
        debug("OWN LINE", key, "instead of", idea["say"])
        return await say_line(s, key, name)

    if action == "answer":
        return await reply(s, "answer", await words("repeat"))
    if action == "done":
        return await reply(s, "done", await words("done"))
    if action in ("back", "home"):
        return await reply(s, action, await words(action))
    if action in ("scroll_down", "scroll_up"):
        # Always a written line: it has to match the way the finger moves.
        way = "scroll" if action == "scroll_down" else "scroll_up"
        if passed:  # they scrolled past it, so say what to look for
            return await reply(s, way, await say_line(s, way + "_to", label), then=await say_line(s, "point", label), watch=label)
        return await reply(s, way, await say_line(s, way))
    if action == "type":
        return await reply(s, "type", await words("type"), target)
    if target["type"] == "slider":  # they move it until they're happy, so leave them to it
        s.active = False
        return await reply(s, "explain", await words("slider"), target)
    if checks.is_money_app(target, screen.home):  # TapJi stops at the door
        s.active = False
        return await reply(s, "point", await words("money", label), target, final=True)
    named = target["visible"] and len(label) <= 40 and checks.sayable(label)
    return await reply(s, "point", await words("point" if named else "here", label), target)


async def they_asked_for(s: Session, target: dict, goal: str, said: str, screen: Screen) -> bool | None:
    """Sarvam Prism: a second opinion before pointing at something like Delete or Buy, or a button in a script this
    code has no list of risky words for. None means it isn't certain either way, so ask them."""
    asked, s.asked = s.asked if said and goal else "", ""
    facts = {"person_wants": goal or said, "page": screen.app, "button": target["label"]}
    if goal and said:
        facts |= {"they_were_asked": next((t["tapji"] for t in reversed(s.talk) if "tapji" in t), ""), "they_answered": said}
    try:
        answer, sure = await sarvam.decide(
            facts, "Is pressing this button clearly part of what the person wants?",
            {"yes": "Yes, it does what they asked for", "no": "No, it could delete, pay for or switch off something they didn't mention"})
    except Exception:
        log.exception("No second opinion, so not pointing at it")
        return False
    debug("RISKY", target["label"], answer, round(sure, 2))
    if answer != "yes":
        return False if sure >= 0.7 else None
    just_agreed = asked == checks.risky_word(target)
    return True if just_agreed or sure >= (0.8 if checks.lasts(target) else 0.6) else None


async def check_message(s: Session, items: list[dict]) -> dict:
    text = [i["label"] for i in items]
    try:
        verdict, sure = await sarvam.decide(
            {"text_on_screen": text},
            "This is a phone screen with a message conversation open. Judge only the message someone sent, "
            "not the app's own buttons. Is it a scam?", VERDICTS)
    except Exception:
        log.exception("Couldn't judge the message, so saying it's not sure")
        verdict, sure = "not_sure", 1.0
    if verdict == "no_warning_signs" and sure < 0.7:
        verdict = "not_sure"
    if verdict != "likely_scam":
        return await reply(s, "verdict", await say_line(s, "unsure" if verdict == "not_sure" else "no_signs"), verdict=verdict)
    # The verdict and the advice are always written lines. Only the reason between them is a model's, and it's checked.
    first, reason, last = await asyncio.gather(say_line(s, "scam"), why_scam(s, text), say_line(s, "scam_do"))
    return await reply(s, "verdict", " ".join(filter(None, (first, reason, last))), verdict=verdict)


async def why_scam(s: Session, text: list[str]) -> str:
    """Sarvam 105B: the main warning sign. Nothing if it isn't fit to say, or takes too long."""
    try:
        reason = await asyncio.wait_for(sarvam.write(REASON, {"text_on_screen": text}, s.language), 5)
    except Exception:
        log.exception("No reason given")
        return ""
    return reason if checks.good_reason(reason, s.language) else ""


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/ask")
async def ask(session: str = Form(), screen: str = Form(), text: str = Form(""),
              language: str = Form(""), in_task: bool = Form(True), audio: UploadFile | None = File(None)):
    """They spoke. `text` and `language` stand in for audio when testing."""
    try:
        seen = Screen.model_validate_json(screen)
    except ValidationError:
        raise HTTPException(422, "screen is not valid")
    if safety.is_blocked(seen.package):
        return blocked()

    s = get_session(session)
    if audio:
        clip = await audio.read(MAX_AUDIO + 1)
        if len(clip) > MAX_AUDIO:
            raise HTTPException(413, "audio is too long")
        text, heard, sure = await sarvam.listen(clip)
        debug("HEARD", heard, round(sure, 2), text)
        # Keep the language during a task, so one short word can't switch it.
        if heard in LANGUAGES and sure >= 0.6 and not (in_task and s.active):
            s.language = heard
    elif language in LANGUAGES:
        s.language = language

    if not text.strip():
        return await reply(s, "answer", await say_line(s, "repeat"))
    s.active = in_task  # it may have ended on the phone, for example because a call started
    s.talk.append({"person": text})
    return await guide(s, seen, text)


class Speak(BaseModel):
    text: str
    language: str


@app.post("/speak")
async def speak(request: Speak):
    """The voice for something TapJi has just said, and nothing else."""
    if (request.language, request.text) not in said:
        raise HTTPException(404, "TapJi didn't say that")
    return {"audio": await sarvam.speak(request.text, request.language)}


@app.post("/next")
async def next_step(request: NextRequest):
    """The screen changed during a task."""
    if safety.is_blocked(request.screen.package):
        return blocked()
    s = get_session(request.session)
    if not s.active:
        return await reply(s, "stop", await say_line(s, "stop"))
    return await guide(s, request.screen)
