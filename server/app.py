"""TapJi server. The phone sends what's on screen; this replies with one thing to point at."""

import logging
import os
from collections import OrderedDict
from dataclasses import dataclass, field

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, ValidationError

import safety
import sarvam
from lines import LANGUAGES, LINES, line

load_dotenv()
log = logging.getLogger("tapji")
app = FastAPI(title="TapJi")

MAX_STEPS = 20
MIN_SURE = 0.5  # below this, look elsewhere instead of guessing
SURE_ENOUGH_TO_STOP_LOOKING = 0.9  # needed while part of the list hasn't been seen
MAX_SESSIONS = 200
MAX_AUDIO = 3_000_000

REQUESTS = {
    "guide": "Wants to do or change something on the phone, or describes a problem with it",
    "why": "Asks why they should press the thing they were just shown",
    "check_message": "Asks whether a message on screen is real, safe or a scam",
    "send_money": "Wants to send money or pay someone",
    "stop": "Wants to stop or cancel the help",
    "unclear": "Cannot tell what they want",
}
VERDICTS = {
    "likely_scam": "Shows clear signs of a scam: threats, urgency, prizes, strange links or "
                   "numbers, or asks for a code, PIN or money",
    "not_sure": "Has something unusual, but not enough to call it a scam",
    "no_warning_signs": "An ordinary message, such as family news, a reminder, an appointment or a "
                        "delivery update, with nothing asked for",
}
VERDICT_TASK = {
    "likely_scam": "Say this looks like a scam, give the main warning sign, and say not to reply, call or click.",
    "not_sure": "Say you are not sure about this message, why, and to ask family before acting.",
    "no_warning_signs": "Say you see no warning signs, but never to share a code or PIN. Never say it is safe or real.",
}


class Item(BaseModel):
    id: int
    label: str = ""
    type: str = ""
    clickable: bool = False
    password: bool = False
    checked: bool | None = None  # switches only
    visible: bool = True  # False if the label is only for screen readers


class Screen(BaseModel):
    package: str
    app: str = ""
    home: bool = False  # the launcher: home screen or app list
    can_scroll_down: bool = False
    can_scroll_up: bool = False
    items: list[Item] = []


class NextRequest(BaseModel):
    session: str
    screen: Screen


@dataclass
class Session:
    language: str = "hi-IN"
    goal: str = ""
    steps: int = 0
    history: list[str] = field(default_factory=list)
    sent_to: str = ""  # the button last pointed at
    arrived: bool = False  # on the page that button leads to
    turned: bool = False  # reached the end of this list, now looking back up
    looked_twice: bool = False  # a quick flick can fly past the right button, so look again once
    pointed: dict[str, int] = field(default_factory=dict)  # how often each button was suggested
    dead_ends: set[str] = field(default_factory=set)  # buttons that didn't help
    switch: tuple[str, bool] | None = None  # the switch just pointed at, and its state then


sessions: OrderedDict[str, Session] = OrderedDict()


def get_session(key: str) -> Session:
    session = sessions.setdefault(key, Session())
    sessions.move_to_end(key)
    while len(sessions) > MAX_SESSIONS:
        sessions.popitem(last=False)
    return session


async def reply(s: Session, action: str, say: str, target: dict | None = None, **extra) -> dict:
    try:
        audio = await sarvam.speak(say, s.language)
    except Exception:
        log.exception("Speech failed, sending text only")
        audio = None
    return {"action": action, "say": say, "audio": audio, "language": s.language,
            "target": {"id": target["id"], "label": target["label"]} if target else None, **extra}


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
    return {"action": "blocked", "say": None, "audio": None, "language": None, "target": None}


async def guide(s: Session, screen: Screen, items: list[dict]) -> dict:
    if s.steps >= MAX_STEPS:
        s.goal = ""
        return await reply(s, "stop", await say_line(s, "lost"))
    s.steps += 1

    if s.switch:  # they flipped the switch they came for
        label, before = s.switch
        if any(i["label"] == label and i["checked"] is (not before) for i in items):
            s.goal, s.switch = "", None
            return await reply(s, "done", await say_line(s, "done"))

    if s.sent_to and s.sent_to.lower() == screen.app.lower():
        s.arrived = True  # a page named after the button they were sent to is the right page

    where = "Phone home screen" if screen.home else screen.app or screen.package
    look = where_to_look(s, screen)
    target, sure, place = await sarvam.pick(
        s.goal, where, [i for i in items if i["label"] not in s.dead_ends])
    if target and sure >= (SURE_ENOUGH_TO_STOP_LOOKING if look else MIN_SURE):
        # Check it again in code: it must be on screen and usable.
        target = safety.find_target(items, target["id"], target["label"])
        if target and target["type"] == "slider":
            say = await sarvam.write(
                "They have reached the control they need. Say how to use it to reach their goal. "
                "On a slider, left is less and right is more.",
                {"goal": s.goal, "screen": where, "control": target["label"]}, s.language)
            s.goal = ""
            return await reply(s, "explain", say, target)
        if target:
            label = target["label"]
            s.switch = (label, target["checked"]) if target["checked"] is not None else None
            s.history.append(f"pointed at {label}")
            s.sent_to, s.arrived, s.turned, s.looked_twice = label, False, False, False
            s.pointed[label] = s.pointed.get(label, 0) + 1
            if s.pointed[label] >= 3:
                s.dead_ends.add(label)  # last try
            # Never name a button by words they can't see.
            say = await say_line(s, "point" if target["visible"] else "here", label)
            return await reply(s, "point", say, target)

    if look and (screen.home or s.arrived or place != "wrong"):
        s.looked_twice = s.looked_twice or (s.turned and look == "scroll")
        s.turned = look == "scroll_up"
        return await reply(s, look, await say_line(s, look))
    if not screen.home:
        if s.arrived:
            s.dead_ends.add(s.sent_to)
        s.arrived = s.turned = s.looked_twice = False
        return await reply(s, "back", await say_line(s, "back"))
    s.goal = ""
    return await reply(s, "stop", await say_line(s, "lost"))


def where_to_look(s: Session, screen: Screen) -> str | None:
    """Down to the end of the list, back up, and down once more. None once that's all done."""
    if screen.can_scroll_down and not s.turned:
        return "scroll"
    if screen.can_scroll_up and not (s.looked_twice and not s.turned):
        return "scroll_up"
    return "scroll" if screen.can_scroll_down and not s.looked_twice else None


async def check_message(s: Session, items: list[dict]) -> dict:
    text = [i["label"] for i in items]
    verdict, sure = await sarvam.decide(
        {"text_on_screen": text}, 
        "This is a phone screen with a message conversation open. Judge only the message someone sent, "
        "not the app's own buttons. Is it a scam?", VERDICTS)
    if verdict == "no_warning_signs" and sure < 0.7:
        verdict = "not_sure"
    say = await sarvam.write(VERDICT_TASK[verdict], {"text_on_screen": text}, s.language)
    return await reply(s, "verdict", say, verdict=verdict)


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/ask")
async def ask(session: str = Form(), screen: str = Form(), text: str = Form(""),
              language: str = Form(""), audio: UploadFile | None = File(None)):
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
        if os.environ.get("TAPJI_DEBUG"):  # off unless you ask for it: this shows what people said
            print(f"HEARD {heard} {sure:.2f} {text}", flush=True)
        # Keep the language during a task, so one short word can't switch it.
        if heard in LANGUAGES and sure >= 0.6 and not s.goal:
            s.language = heard
    elif language in LANGUAGES:
        s.language = language

    if not text.strip():
        return await reply(s, "ask", await say_line(s, "repeat"))

    items = safety.clean_items([i.model_dump() for i in seen.items])
    kind, sure = await sarvam.decide(
        {"person_said": text, "being_helped_with": s.goal or None},
        "What does this person want from their phone helper?", REQUESTS)

    if kind == "unclear" or sure < 0.4:
        return await reply(s, "ask", await say_line(s, "repeat"))
    if kind == "stop":
        s.goal = ""
        return await reply(s, "stop", await say_line(s, "stop"))
    if kind == "send_money":
        s.goal = ""
        found = safety.find_money_app(items)
        if found:
            return await reply(s, "point", await say_line(s, "money", found["label"]), found, final=True)
        return await reply(s, "stop", await say_line(s, "no_money_app"))
    if kind == "check_message":
        s.goal = ""
        return await check_message(s, items)
    if kind == "why" and s.goal:
        say = await sarvam.write(
            "Explain why the last step helps them reach their goal.",
            {"goal": s.goal, "last_step": s.history[-1:], "question": text}, s.language)
        return await reply(s, "why", say)

    s = sessions[session] = Session(language=s.language, goal=text)
    return await guide(s, seen, items)


@app.post("/next")
async def next_step(request: NextRequest):
    """The screen changed during a task."""
    if safety.is_blocked(request.screen.package):
        return blocked()
    s = get_session(request.session)
    if not s.goal:
        return await reply(s, "stop", await say_line(s, "stop"))
    items = safety.clean_items([i.model_dump() for i in request.screen.items])
    return await guide(s, request.screen, items)
