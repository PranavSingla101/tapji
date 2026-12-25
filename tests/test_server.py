"""Checks TapJi's own rules with the Sarvam models replaced by stand-ins. Needs no API key."""

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))
import app as tapji  # noqa: E402
import safety  # noqa: E402
import sarvam  # noqa: E402


def screen(*labels, package="com.android.settings", **extra):
    items = [{"id": n, "label": label, "clickable": True, **extra} for n, label in enumerate(labels, 1)]
    return {"package": package, "items": items}


@pytest.fixture
def models(monkeypatch):
    """Stand-ins that record what each model was sent."""
    m = {"kind": ("guide", 0.95), "steps": [], "seen": [], "heard": ("", None, 0.0)}

    async def decide(state, question, options):
        m["seen"].append(state)
        return m["kind"]

    async def choose_step(goal, app, items, history, language):
        m["seen"].append(items)
        return m["steps"].pop(0)

    async def write(task, facts, language):
        m["seen"].append(facts)
        return task

    async def speak(text, language):
        return "audio"

    async def listen(audio):
        return m["heard"]

    for f in (decide, choose_step, write, speak, listen):
        monkeypatch.setattr(sarvam, f.__name__, f)
    tapji.sessions.clear()
    return m


client = TestClient(tapji.app)


def ask(where, text="screen is too bright", language="hi-IN", **kw):
    r = client.post("/ask", data={"session": "a", "screen": json.dumps(where), "text": text,
                                  "language": language}, **kw)
    assert r.status_code == 200, r.text
    return r.json()


def go_next(where):
    return client.post("/next", json={"session": "a", "screen": where}).json()


def test_points_then_recovers_from_a_wrong_press_then_explains(models):
    models["steps"] = [{"action": "point", "id": 2, "label": "Display"}, {"action": "back"},
                       {"action": "explain", "say": "Slide it"}]
    first = ask(screen("Battery", "Display"))
    assert first["target"] == {"id": 2, "label": "Display"} and first["say"] == "Display दबाइए।"
    assert go_next(screen("Battery Saver"))["action"] == "back"
    assert go_next(screen("Brightness"))["say"] == "Slide it"


def test_never_points_at_something_that_is_not_there(models):
    models["steps"] = [{"action": "point", "id": 9, "label": "Display"},
                       {"action": "point", "id": 1, "label": "Display"}]
    r = ask(screen("Battery"))
    assert r["action"] == "stop" and r["target"] is None


def test_payment_apps_are_never_read(models):
    pay = screen("Balance", package="net.one97.paytm")
    assert ask(pay)["action"] == "blocked" and go_next(pay)["action"] == "blocked"
    assert models["seen"] == []


def test_codes_and_passwords_never_reach_a_model(models):
    models["steps"] = [{"action": "lost"}]
    where = screen("Your OTP is 482913")
    where["items"].append({"id": 2, "label": "hunter2", "clickable": True, "password": True})
    ask(where)
    sent = json.dumps(models["seen"])
    assert "482913" not in sent and "hunter2" not in sent and "####" in sent


def test_money_points_at_the_app_and_ends(models):
    models["kind"] = ("send_money", 0.9)
    r = ask(screen("Chrome", "Paytm", package="launcher"), "how do I send money")
    assert r["target"]["label"] == "Paytm" and r["final"] is True
    assert go_next(screen("Chrome"))["action"] == "stop"
    assert ask(screen("Chrome", package="launcher"))["target"] is None


def test_an_unsure_all_clear_becomes_not_sure(models, monkeypatch):
    answers = [("check_message", 0.9), ("no_warning_signs", 0.55)]

    async def decide(*_):
        return answers.pop(0)

    monkeypatch.setattr(sarvam, "decide", decide)
    assert ask(screen("Hello"), "is this real?")["verdict"] == "not_sure"


def test_a_short_word_does_not_switch_language_mid_task(models):
    clip = {"files": {"audio": ("q.wav", b"x")}}
    models["steps"] = [{"action": "scroll"}]
    models["heard"] = ("ਸਕ੍ਰੀਨ", "pa-IN", 0.95)
    assert ask(screen("A"), "", **clip)["language"] == "pa-IN"
    models["kind"], models["heard"] = ("why", 0.9), ("haan", "hi-IN", 0.95)
    assert ask(screen("A"), "", **clip)["language"] == "pa-IN"


def test_stops_after_too_many_steps(models):
    models["steps"] = [{"action": "scroll"}] * 20
    ask(screen("A"))
    assert [go_next(screen("A"))["action"] for _ in range(12)][-1] == "stop"


def test_unknown_words_and_bad_screens(models):
    assert ask(screen("A"), "")["action"] == "ask"
    assert client.post("/ask", data={"session": "a", "screen": "nope"}).status_code == 422
    assert safety.is_blocked("com.example.mybank") and not safety.is_blocked("com.whatsapp")
