"""TapJi server. The phone sends what's on screen; this replies with one thing to point at."""

import logging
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

MAX_STEPS = 12
MIN_SURE = 0.35  # below this, say "I can't find it" instead of guessing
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
    "no_warning_signs": "An ordinary message with no signs of a scam",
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


class Screen(BaseModel):
    package: str
    app: str = ""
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

    where = screen.app or screen.package
    action, target, sure = await sarvam.pick(s.goal, where, items)
    if target:  # check it again in code: it must be on screen and pressable
        target = safety.find_target(items, target["id"], target["label"])
    if sure >= MIN_SURE:
        if target:
            s.history.append(f"pointed at {target['label']}")
            return await reply(s, "point", await say_line(s, "point", target["label"]), target)
        if action in ("back", "scroll"):
            s.history.append(action)
            return await reply(s, action, await say_line(s, action))
        if action == "explain":
            say = await sarvam.write(
                "They have reached the control they need. Say how to use it to reach their goal. "
                "On a slider, left is less and right is more.",
                {"goal": s.goal, "screen": where, "controls": [i["label"] for i in items]}, s.language)
            s.goal = ""
            return await reply(s, "explain", say)
    s.goal = ""
    return await reply(s, "stop", await say_line(s, "lost"))


async def check_message(s: Session, items: list[dict]) -> dict:
    text = [i["label"] for i in items]
    verdict, sure = await sarvam.decide(
        {"text_on_screen": text}, "Is the message on this phone screen a scam?", VERDICTS)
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

    s.goal, s.steps, s.history = text, 0, []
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
