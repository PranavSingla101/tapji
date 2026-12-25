"""Checks TapJi's own rules with the Sarvam models replaced by stand-ins. Needs no API key."""

import asyncio
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))
import app as tapji  # noqa: E402
import safety  # noqa: E402
import sarvam  # noqa: E402


def screen(*labels, package="com.android.settings", **about):
    items = [{"id": n, "label": label, "type": "button", "clickable": True} for n, label in enumerate(labels, 1)]
    return {"package": package, "items": items, **about}


def button(n, label, **extra):
    return {"id": n, "label": label, "type": "button", "clickable": True, "checked": None, "visible": True, **extra}


NOTHING_HERE = (None, 0.9, "wrong")


@pytest.fixture
def models(monkeypatch):
    """Stand-ins that record what each model was sent."""
    m = {"kind": ("guide", 0.95), "steps": [], "seen": [], "heard": ("", None, 0.0)}

    async def decide(state, question, options):
        m["seen"].append(state)
        return m["kind"]

    async def pick(goal, app, items, passed=()):
        m["seen"].append([*items, *passed])
        return m["steps"].pop(0)

    async def write(task, facts, language):
        m["seen"].append(facts)
        return task

    async def speak(text, language):
        return "audio"

    async def listen(audio):
        return m["heard"]

    for f in (decide, pick, write, speak, listen):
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
    models["steps"] = [(button(2, "Display"), 0.9, "menu"), NOTHING_HERE,
                       (button(1, "Brightness", type="slider"), 0.9, "right")]
    first = ask(screen("Battery", "Display"))
    assert first["target"] == {"id": 2, "label": "Display"} and first["say"] == "Display दबाइए।"
    assert go_next(screen("Battery Saver"))["action"] == "back"
    slider = screen("Brightness")
    slider["items"][0].update(type="slider", clickable=False)
    last = go_next(slider)
    assert last["action"] == "explain" and last["target"]["label"] == "Brightness"


def test_never_points_at_something_that_is_not_there(models):
    models["steps"] = [(button(9, "Display"), 0.9, "menu"), (button(1, "Display"), 0.9, "menu")]
    for _ in range(2):
        assert ask(screen("Battery"))["target"] is None


def test_looks_elsewhere_instead_of_guessing(models):
    models["steps"] = [(button(1, "Battery"), 0.3, "menu")] * 5
    assert ask(screen("Battery", can_scroll_down=True))["action"] == "scroll"
    assert ask(screen("Battery", can_scroll_up=True))["action"] == "scroll_up"
    assert ask(screen("Battery"))["action"] == "back"
    assert ask(screen("Battery", home=True, can_scroll_down=True))["action"] == "scroll"
    assert ask(screen("Battery", home=True))["action"] == "stop"


def test_goes_back_from_a_wrong_page_even_if_it_scrolls(models):
    models["steps"] = [NOTHING_HERE]
    assert ask(screen("Battery Saver", can_scroll_down=True))["action"] == "back"


def test_does_not_name_a_button_by_words_nobody_can_see(models):
    s = screen("Make larger")
    s["items"][0]["visible"] = False
    models["steps"] = [(button(1, "Make larger"), 0.9, "right")]
    assert ask(s, language="en-IN")["say"] == "Press here."


def test_trusts_the_page_it_sent_them_to(models):
    models["steps"] = [(button(1, "Display"), 0.9, "menu"), NOTHING_HERE]
    ask(screen("Display"))
    assert go_next(screen("Dark theme", app="Display", can_scroll_down=True))["action"] == "scroll"


def test_never_goes_back_to_a_dead_end(models):
    """What happened to the first person who spoke to TapJi: System, back, System, back..."""
    models["steps"] = [(button(1, "System"), 0.95, "menu"), NOTHING_HERE, (None, 0.9, "menu")]
    assert ask(screen("System", can_scroll_up=True))["action"] == "point"
    assert go_next(screen("Languages", app="System"))["action"] == "back"
    assert go_next(screen("System", can_scroll_up=True))["action"] == "scroll_up"
    assert "System" not in str(models["seen"][-1])


def test_a_weak_guess_waits_until_the_whole_list_is_seen(models):
    models["steps"] = [(button(1, "System"), 0.85, "menu")] * 4
    assert ask(screen("System", can_scroll_down=True))["action"] == "scroll"
    assert go_next(screen("System", can_scroll_up=True, seen_bottom=True))["action"] == "scroll_up"
    ends = {"seen_bottom": True, "seen_top": True}
    assert go_next(screen("System", can_scroll_down=True, missed="below", **ends))["action"] == "scroll"
    assert go_next(screen("System", can_scroll_down=True, **ends))["action"] == "point"


def test_says_which_way_to_a_button_they_flew_past(models):
    models["steps"] = [({"id": -1, "label": "Display", "type": "button", "clickable": True, "visible": True,
                         "checked": None, "where": "above"}, 0.95, "menu")]
    r = ask(screen("System", can_scroll_up=True, passed=[{"label": "Display", "where": "above"}]), language="en-IN")
    assert (r["action"], r["watch"], r["then"]) == ("scroll_up", "Display", "Press Display.")
    assert "Display" in r["say"] and r["target"] is None


def test_done_ends_the_task_instead_of_starting_one(models):
    """The first person said "it's lower now" and was told to say it again."""
    models["steps"] = [(button(1, "Display"), 0.9, "menu")]
    ask(screen("Display"))
    models["kind"] = ("finished", 0.9)
    assert ask(screen("Display"), "हो गया")["action"] == "done"
    assert tapji.sessions["a"].goal == "" and tapji.sessions["a"].last_goal


def test_why_still_works_after_the_task(models):
    tapji.sessions["a"] = tapji.Session(last_goal="brightness")
    models["kind"] = ("why", 0.9)
    assert ask(screen("Display"), "ये क्यों?")["action"] == "why"


def test_does_not_say_no_problem_when_nobody_did_anything_wrong(models):
    models["steps"] = [NOTHING_HERE] * 2
    assert ask(screen("Battery Saver"), language="en-IN")["say"] == "First, go back from here."
    assert ask(screen("Chats", package="com.whatsapp"), language="en-IN")["action"] == "home"


def test_only_speaks_what_tapji_said(models):
    models["steps"] = [(button(1, "Display"), 0.9, "menu")]
    r = ask(screen("Display"))
    assert client.post("/speak", json={"text": r["say"], "language": "hi-IN"}).json() == {"audio": "audio"}
    assert client.post("/speak", json={"text": "anything else", "language": "hi-IN"}).status_code == 404


def test_stops_suggesting_a_button_after_three_tries(models):
    models["steps"] = [(button(1, "Help"), 0.95, "menu"), NOTHING_HERE] * 4
    ask(screen("Help"))
    for _ in range(5):
        go_next(screen("Help"))
    go_next(screen("Help"))
    assert "Help" not in str(models["seen"][-1])


def test_says_done_when_the_switch_flips(models):
    def dark(on):
        s = screen("Dark theme")
        s["items"][0].update(type="switch", checked=on)
        return s

    models["steps"] = [(button(1, "Dark theme", type="switch", checked=False), 0.9, "right")] * 2
    assert ask(dark(False))["action"] == "point"
    assert go_next(dark(False))["action"] == "point"
    assert go_next(dark(True))["action"] == "done"


def test_payment_apps_are_never_read(models):
    pay = screen("Balance", package="net.one97.paytm")
    assert ask(pay)["action"] == "blocked" and go_next(pay)["action"] == "blocked"
    assert models["seen"] == []


def test_an_app_listed_twice_is_offered_once(monkeypatch):
    asked = {}

    class Decisions:
        async def create(self, questions, **_):
            asked.update(questions["next"]["criteria"])
            answer = type("A", (), {"choice": "press_1", "probabilities": {"press_1": 0.9, "none": 0.1}})
            return type("R", (), {"answers": {"next": answer, "place": answer}})

    monkeypatch.setattr(sarvam, "client", lambda: type("C", (), {"decisions": Decisions()}))
    target, *_ = asyncio.run(sarvam.pick("goal", "home", [button(1, "Settings"), button(2, "Settings")]))
    assert target["id"] == 1 and list(asked) == ["press_1", "none"]


def test_codes_and_passwords_never_reach_a_model(models):
    models["steps"] = [NOTHING_HERE]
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
    models["steps"] = [NOTHING_HERE]
    models["heard"] = ("ਸਕ੍ਰੀਨ", "pa-IN", 0.95)
    assert ask(screen("A"), "", **clip)["language"] == "pa-IN"
    models["kind"], models["heard"] = ("why", 0.9), ("haan", "hi-IN", 0.95)
    assert ask(screen("A"), "", **clip)["language"] == "pa-IN"


def test_other_languages_are_translated_without_changing_the_button_name(models, monkeypatch):
    sent = []

    async def translate_line(english, language):
        sent.append(english)
        return "{label} টিপুন।"

    monkeypatch.setattr(sarvam, "translate_line", translate_line)
    models["steps"] = [(button(1, "Display"), 0.9, "menu")]
    assert ask(screen("Display"), language="bn-IN")["say"] == "Display টিপুন।"
    assert sent == ["Press {label}."]


def test_falls_back_to_english_if_translation_fails(models, monkeypatch):
    async def broken(*_):
        raise RuntimeError

    monkeypatch.setattr(sarvam, "translate_line", broken)
    models["steps"] = [(button(1, "Display"), 0.9, "menu")]
    assert ask(screen("Display"), language="ta-IN")["say"] == "Press Display."


def test_stops_after_too_many_steps(models):
    models["steps"] = [NOTHING_HERE] * 30
    ask(screen("A"))
    assert [go_next(screen("A"))["action"] for _ in range(20)][-1] == "stop"


def test_unknown_words_and_bad_screens(models):
    assert ask(screen("A"), "")["action"] == "ask"
    assert client.post("/ask", data={"session": "a", "screen": "nope"}).status_code == 422
    assert safety.is_blocked("com.example.mybank") and not safety.is_blocked("com.whatsapp")
