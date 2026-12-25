"""TapJi server. The phone sends what's on screen; this replies with one thing to point at."""

import asyncio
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
SETTINGS = {"com.android.settings", "com.android.systemui"}
MAX_AUDIO = 3_000_000

REQUESTS = {
    "guide": "Names something new: a thing they want to do or change on the phone, or a part of it "
             "that is not working or is hard to use, even if it means dropping what they were doing",
    "why": "Asks a question about the last step: why press it, or what it does",
    "next": "Asks what to do now, or to hear the last step again",
    "finished": "Says it worked, it is done, it is better now, or thanks the helper",
    "not_working": "Says the help did not work, nothing changed, or it is still a problem",
    "check_message": "Asks whether a message on screen is real, safe or a scam",
    "send_money": "Wants to send money or pay someone",
    "stop": "Says stop, cancel or leave it, and nothing more",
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


class Passed(BaseModel):
    """A button that scrolled by and isn't on screen now."""
    label: str
    type: str = "button"
    where: str  # "above" or "below"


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


class NextRequest(BaseModel):
    session: str
    screen: Screen


@dataclass
class Session:
    language: str = "hi-IN"
    goal: str = ""
    last_goal: str = ""  # so "it worked" or "why?" still make sense once the task is over
    last_said: str = ""
    steps: int = 0
    history: list[str] = field(default_factory=list)
    sent_to: str = ""  # the button last pointed at
    arrived: bool = False  # on the page that button leads to
    second_looks: int = 0  # at parts of a list that flew past too fast to read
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


said: OrderedDict[tuple[str, str], None] = OrderedDict()  # the only things /speak will say


async def reply(s: Session, action: str, say: str, target: dict | None = None, then: str = "", **extra) -> dict:
    """Sent before the voice is ready, so the finger appears at once. The phone asks /speak for the sound."""
    for text in filter(None, (say, then)):
        said[(s.language, text)] = None
        asyncio.create_task(prepare_voice(text, s.language))
    while len(said) > 1000:
        said.popitem(last=False)
    s.last_said = say
    return {"action": action, "say": say, "then": then or None, "language": s.language,
            "target": {"id": target["id"], "label": target["label"]} if target else None, **extra}


async def prepare_voice(text: str, language: str) -> None:
    try:
        await sarvam.speak(text, language)
    except Exception:
        log.exception("Speech failed")


def finish(s: Session) -> None:
    s.last_goal, s.goal = s.goal or s.last_goal, ""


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


async def guide(s: Session, screen: Screen, items: list[dict]) -> dict:
    if s.steps >= MAX_STEPS:
        finish(s)
        return await reply(s, "stop", await say_line(s, "lost"))
    s.steps += 1

    if s.switch:  # they flipped the switch they came for
        label, before = s.switch
        if any(i["label"] == label and i["checked"] is (not before) for i in items):
            finish(s)
            s.switch = None
            return await reply(s, "done", await say_line(s, "done"))

    if s.sent_to and s.sent_to.lower() == screen.app.lower():
        s.arrived = True  # a page named after the button they were sent to is the right page

    where = "Phone home screen" if screen.home else screen.app or screen.package
    look = where_to_look(s, screen)
    visible = [i for i in items if i["label"] not in s.dead_ends]
    here = {i["label"] for i in visible}
    passed = [{"id": -n, "label": safety.CODE.sub("####", p.label), "type": p.type, "clickable": True, "visible": True, "checked": None, "where": p.where}
              for n, p in enumerate(screen.passed, 1) if p.label not in s.dead_ends | here]
    target, sure, place = await sarvam.pick(s.goal, where, visible, passed)

    if os.environ.get("TAPJI_DEBUG"):
        print(f"CHOSE {target and target['label']} {sure:.2f} {place} look={look} arrived={s.arrived} on={where} "
              f"items={[i['label'] for i in visible]} passed={[(p['label'], p['where']) for p in passed]}", flush=True)
    if target and sure >= (SURE_ENOUGH_TO_STOP_LOOKING if look else MIN_SURE):
        if target.get("where"):  # they scrolled past it, so say which way it is and what to look for
            label, way = target["label"], "scroll" if target["where"] == "below" else "scroll_up"
            pointed_at(s, target)
            return await reply(s, way, await say_line(s, way + "_to", label),
                               then=await say_line(s, "point", label), watch=label)
        # Check it again in code: it must be on screen and usable.
        target = safety.find_target(items, target["id"], target["label"])
        if target and target["type"] == "slider":
            say = await sarvam.write(
                "They have reached the control they need. Say how to use it to reach their goal. "
                "On a slider, left is less and right is more.",
                {"goal": s.goal, "screen": where, "control": target["label"]}, s.language)
            finish(s)
            return await reply(s, "explain", say, target)
        if target and not target["visible"] and any(i["type"] == "slider" for i in items):
            finish(s)  # a plus or minus beside a slider: they press it until they're happy
            return await reply(s, "explain", await say_line(s, "here_more"), target)
        if target:
            pointed_at(s, target)
            # Never name a button by words they can't see.
            say = await say_line(s, "point" if target["visible"] else "here", target["label"])
            return await reply(s, "point", say, target)

    if look and (screen.home or s.arrived or place != "wrong"):
        s.second_looks += screen.missed is not None
        return await reply(s, look, await say_line(s, look))
    if screen.home:
        finish(s)
        return await reply(s, "stop", await say_line(s, "lost"))
    if s.steps == 1:  # they asked from somewhere unrelated. Nobody pressed anything wrong
        if screen.package in SETTINGS:
            return await reply(s, "back", await say_line(s, "back_first"))
        return await reply(s, "home", await say_line(s, "home_first"))
    if s.arrived:  # TapJi's mistake, not theirs
        if place != "menu":
            s.dead_ends.add(s.sent_to)
        s.arrived = False
        return await reply(s, "back", await say_line(s, "back_dead"))
    return await reply(s, "back", await say_line(s, "back"))


def pointed_at(s: Session, target: dict) -> None:
    label = target["label"]
    s.switch = (label, target["checked"]) if target["checked"] is not None else None
    s.history.append(f"pointed at {label}")
    s.sent_to, s.arrived, s.second_looks = label, False, 0
    s.pointed[label] = s.pointed.get(label, 0) + 1
    if s.pointed[label] >= 3:
        s.dead_ends.add(label)  # last try


def where_to_look(s: Session, screen: Screen) -> str | None:
    """Towards any part of the list that hasn't been seen yet. None once it's all known."""
    if screen.missed and s.second_looks < 4:
        return "scroll_up" if screen.missed == "above" else "scroll"
    if screen.can_scroll_down and not screen.seen_bottom:
        return "scroll"
    if screen.can_scroll_up and not screen.seen_top:
        return "scroll_up"
    return None


async def what_they_mean(s: Session, text: str) -> tuple[str, float]:
    state: dict = {"person_says_now": text}
    options = REQUESTS
    if s.goal or s.last_goal:
        state["background"] = {k: v for k, v in {
            "task_in_progress": s.goal, "last_finished_task": s.last_goal, "helper_said_before": s.last_said}.items() if v}
    else:  # nothing has been tried yet, so it can't have worked or failed
        options = {k: v for k, v in REQUESTS.items() if k not in ("why", "next", "finished", "not_working")}
    kind, sure = await sarvam.decide(
        state, "What does the person mean by what they say now? Go by their words. "
               "The background only helps with short replies such as 'why?' or 'done'.", options)
    # Wrongly ending the help is worse than wrongly offering it, so a weak guess means help.
    if kind in ("finished", "stop", "why", "next", "not_working") and sure < 0.5:
        kind = "guide"
    return kind, sure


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
              language: str = Form(""), in_task: bool = Form(True), audio: UploadFile | None = File(None)):
    """They spoke. `text` and `language` stand in for audio when testing."""
    try:
        seen = Screen.model_validate_json(screen)
    except ValidationError:
        raise HTTPException(422, "screen is not valid")
    if safety.is_blocked(seen.package):
        return blocked()

    s = get_session(session)
    if not in_task:  # it ended on the phone, for example because a call started
        finish(s)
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
    kind, sure = await what_they_mean(s, text)
    if os.environ.get("TAPJI_DEBUG"):
        print(f"MEANT {kind} {sure:.2f} {text!r} goal={s.goal!r} last={s.last_goal!r} said={s.last_said!r}", flush=True)

    if kind == "unclear" or sure < 0.25:
        return await reply(s, "ask", await say_line(s, "repeat"))
    if kind == "finished":
        finish(s)
        return await reply(s, "done", await say_line(s, "great"))
    if kind == "stop":
        finish(s)
        return await reply(s, "stop", await say_line(s, "stop"))
    if kind == "send_money":
        finish(s)
        found = safety.find_money_app(items)
        if found:
            return await reply(s, "point", await say_line(s, "money", found["label"]), found, final=True)
        return await reply(s, "stop", await say_line(s, "no_money_app"))
    if kind == "check_message":
        finish(s)
        return await check_message(s, items)
    goal = s.goal or s.last_goal
    if kind == "why" and goal:
        say = await sarvam.write(
            "Answer their question about the last step: why it helps them reach their goal.",
            {"goal": goal, "last_step": s.history[-1:], "question": text}, s.language)
        return await reply(s, "why", say)
    if kind in ("next", "not_working") and goal:
        s.goal = goal  # pick up from the screen they're on
        if kind == "not_working":  # what TapJi learnt didn't help, so look with fresh eyes
            s.dead_ends, s.pointed, s.second_looks = set(), {}, 0
        s.steps = max(s.steps, 1)
        return await guide(s, seen, items)

    s = sessions[session] = Session(language=s.language, goal=text)
    return await guide(s, seen, items)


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
    if not s.goal:
        return await reply(s, "stop", await say_line(s, "stop"))
    items = safety.clean_items([i.model_dump() for i in request.screen.items])
    return await guide(s, request.screen, items)
