"""Checks TapJi's own rules, with the models replaced by stand-ins. Needs no API key."""

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))
import app as tapji  # noqa: E402
import brain  # noqa: E402
import checks  # noqa: E402
import safety  # noqa: E402
import sarvam  # noqa: E402


def screen(*labels, package="com.android.settings", **about):
    items = [{"id": n, "label": label, "type": "button", "clickable": True} for n, label in enumerate(labels, 1)]
    return {"package": package, "items": items, **about}


def idea(action, number=None, name=None, say="", **more):
    return {"action": action, "id": number, "name": name, "say": say, **more}


@pytest.fixture
def models(monkeypatch):
    """`ideas` is what the brain says, in order. The rest records what each model was sent."""
    m = {"ideas": [], "facts": [], "problems": [], "seen": [], "decide": ("yes", 0.9), "heard": ("", None, 0.0), "harder": [], "down": False}

    async def think(prompt, question, harder=False):
        m["harder"].append(harder)
        if m["down"]:
            raise sarvam.Down
        facts, _, problem = question.partition("\n\nYour last suggestion")
        m["facts"].append(json.loads(facts))
        m["problems"].append(problem)
        nxt = m["ideas"].pop(0) if m["ideas"] else idea("nonsense")
        return nxt if isinstance(nxt, str) else json.dumps(nxt)

    async def decide(state, question, options):
        m["seen"].append(state)
        return m["decide"]

    async def write(task, facts, language):
        m["seen"].append(facts)
        return task

    async def speak(text, language):
        return "audio"

    async def listen(audio):
        return m["heard"]

    for f in (think, decide, write, speak, listen):
        monkeypatch.setattr(sarvam, f.__name__, f)
    tapji.sessions.clear()
    return m


client = TestClient(tapji.app)


def ask(where, text="screen is too bright", language="en-IN", in_task=False, **kw):
    r = client.post("/ask", data={"session": "a", "screen": json.dumps(where), "text": text,
                                  "language": language, "in_task": in_task}, **kw)
    assert r.status_code == 200, r.text
    return r.json()


def go_next(where):
    return client.post("/next", json={"session": "a", "screen": where}).json()


# ---- Following the task ----

def test_points_then_remembers_what_happened(models):
    models["ideas"] = [idea("point", 2, "Display", "Press Display.", new_goal="dim the screen", screen="Settings"),
                       idea("back", say="Go back once.", left_to_do="open Display")]
    first = ask(screen("Battery", "Display"))
    assert first["target"] == {"id": 2, "label": "Display"} and first["say"] == "Press Display."
    assert go_next(screen("Battery Saver", app="Battery", happened=["pressed Battery"]))["action"] == "back"
    facts = models["facts"][1]
    assert "too bright" in facts["goal"] and "dim the screen" in facts["goal"]
    assert facts["what_happened"][0]["told"] == "point Display"
    assert "pressed Battery" in facts["what_happened"][0]["they"]


def test_works_out_a_press_the_app_did_not_report(models):
    models["ideas"] = [idea("point", 1, "SMS", "Press SMS."), idea("back", say="Go back.")]
    ask(screen("SMS"))
    go_next(screen("Rahul"))
    assert "pressed 'SMS'" in models["facts"][1]["what_happened"][0]["they"][0]


def test_notices_what_changed_after_a_press(models):
    models["ideas"] = [idea("point", 4, "SMS", "Press SMS."), idea("point", 1, "Back", "Press Back."), idea("done", say="It's sent.")]
    ask(screen("Back", "Rahul", "Call", "SMS"))
    go_next(screen("Back", "Rahul", "Call", "All is well"))
    go_next(screen("Start chat", "Search"))
    assert [h["then"] for h in models["facts"][-1]["what_happened"]] == [
        {"appeared": ["All is well"], "went_away": ["SMS"]}, "a different page opened"]


def test_notices_a_new_message_that_says_the_same_as_an_old_one(models):
    models["ideas"] = [idea("point", 4, "SMS", "Press SMS."), idea("done", say="It's sent.")]
    ask(screen("Back", "Rahul", "ok", "SMS"))
    go_next(screen("Back", "Rahul", "ok", "ok"))
    assert models["facts"][-1]["what_happened"][0]["then"] == {"appeared": ["ok"], "went_away": ["SMS"]}


def test_an_empty_box_after_pressing_send_means_it_was_sent(models):
    models["ideas"] = [idea("type", 2, "Text message", "Press here and write."), idea("point", 2, "SMS", "Press SMS."), idea("done", say="It's sent.")]

    def chat(*labels):
        where = screen(*labels)
        for i in where["items"]:
            if i["label"] == "Text message":
                i.update(type="words", clickable=False)
        return where

    ask(chat("Rahul", "Text message"))
    go_next({**chat("Rahul", "SMS"), "happened": ["started typing"]})
    go_next(chat("Rahul", "Text message"))
    assert "has been sent" in models["facts"][-1]["what_happened"][-1]["meaning"]


def test_a_message_moving_from_the_box_to_the_chat_is_a_change(models):
    models["ideas"] = [idea("point", 4, "SMS", "Press SMS."), idea("done", say="It's sent.")]
    writing = screen("Back", "Rahul", "ok", "SMS")
    writing["items"][2].update(type="words", clickable=False)
    ask(writing)
    go_next(screen("Back", "Rahul", "ok"))
    assert models["facts"][-1]["what_happened"][0]["then"]["appeared"] == ["ok"]


def test_a_new_request_starts_with_a_clean_memory(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display."), idea("point", 1, "Phone", "Press Phone.", new_goal="call Rahul")]
    ask(screen("Display"))
    ask(screen("Phone"), "call Rahul", in_task=True)
    s = tapji.sessions["a"]
    assert s.goal.startswith("call Rahul") and [h["told"] for h in s.history] == ["point Phone"]


def test_an_answer_keeps_the_task_going(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display."), idea("answer", say="Brightness is in there."),
                       idea("back", say="Go back.")]
    ask(screen("Display"))
    assert ask(screen("Display"), "why?", in_task=True)["action"] == "answer"
    assert go_next(screen("Sound"))["action"] == "back"


def test_nothing_happens_once_the_task_is_over(models):
    models["ideas"] = [idea("done", say="Great.")]
    ask(screen("Display"), "it's fine now")
    assert go_next(screen("Display"))["action"] == "stop"


def test_asking_again_after_it_is_done_starts_again(models):
    models["ideas"] = [idea("point", 1, "Rahul", "Press Rahul."), idea("done", say="It's sent."), idea("point", 1, "Rahul", "Press Rahul.")]
    ask(screen("Rahul"), "message Rahul")
    go_next(screen("Sent"))
    assert ask(screen("Rahul"), "message Rahul")["action"] == "point"
    facts = models["facts"][-1]
    assert facts["goal"] is None and "message Rahul" in facts["finished_task"] and facts["what_happened"] == []
    assert tapji.sessions["a"].active


def test_a_slider_ends_the_task_so_they_can_take_their_time(models):
    models["ideas"] = [idea("point", 1, "Brightness", "Slide this to the left.")]
    where = screen("Brightness")
    where["items"][0].update(type="slider", clickable=False)
    assert ask(where)["action"] == "explain" and not tapji.sessions["a"].active


def test_shows_only_settings_that_changed(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display."), idea("done", say="Done.")]
    ask(screen("Display", phone={"now": {"brightness": "78%", "wi-fi": "on"}}))
    go_next(screen("Display", phone={"now": {"brightness": "20%", "wi-fi": "on"}}))
    assert models["facts"][1]["phone_at_start"] == {"brightness": "78%"}


# ---- The truth about each step ----

def text_page(size="100% of normal", **more):
    return screen("Make larger", "Bold text", phone={"now": {"text size": size, "battery": "80%"}}, **more)


BIGGER = idea("point", 1, "Make larger", "Press Make larger.", setting="text size")


def test_a_wrong_press_is_not_taken_for_the_right_one(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display."), idea("back", say="Go back.")]
    ask(screen("Display"))
    go_next(screen("Volume", happened=["pressed Sound"]))
    assert models["facts"][-1]["what_happened"][0]["they"] == ["pressed Sound"]


def test_a_switch_turning_on_is_a_change(models):
    models["ideas"] = [idea("point", 1, "Wi-Fi", "Press Wi-Fi."), idea("back", say="Go back.")]
    off, on = screen("Wi-Fi", "Bluetooth"), screen("Wi-Fi", "Bluetooth")
    off["items"][0].update(type="switch", checked=False)
    on["items"][0].update(type="switch", checked=True)
    ask(off)
    go_next(on)
    assert models["facts"][-1]["what_happened"][0]["then"] == {"appeared": ["Wi-Fi (on)"], "went_away": ["Wi-Fi (off)"]}


def test_a_setting_that_changed_is_never_called_nothing(models):
    models["ideas"] = [idea("point", 1, "Make larger", "Press Make larger."), idea("back", say="Go back.")]
    ask(text_page())
    go_next(text_page("115% of normal", happened=["pressed Make larger"]))
    step = models["facts"][-1]["what_happened"][0]
    assert step["then"] == "only a setting changed" and "115%" in step["settings_changed"]["text size"]


def test_a_press_that_shows_nothing_may_still_have_worked(models):
    models["ideas"] = [idea("point", 1, "Copy", "Press Copy."), idea("done", say="Copied.")]
    ask(screen("Copy"), "copy this")
    assert go_next(screen("Copy", happened=["pressed Copy"]))["say"] == "Is it sorted now?"
    assert "may still have worked" in models["facts"][-1]["what_happened"][0]["then"]


def test_the_battery_going_down_is_not_a_change(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display."), idea("back", say="Go back.")]
    ask(screen("Display", phone={"now": {"battery": "80%"}}))
    go_next(screen("Display", phone={"now": {"battery": "79%"}}))
    step = models["facts"][-1]["what_happened"][0]
    assert step["then"] == "nothing changed" and "settings_changed" not in step


# ---- They decide when it's finished ----

def test_asks_if_it_is_okay_once_the_setting_changes(models):
    models["ideas"] = [BIGGER]
    ask(text_page(), "letters are too small")
    r = go_next(text_page("115% of normal", happened=["pressed Make larger"]))
    assert (r["action"], r["target"], r["say"]) == ("check", None, "That's changed. Is it okay now?")
    assert len(models["facts"]) == 1 and not tapji.sessions["a"].active


def test_wanting_more_carries_on_and_asks_again(models):
    models["ideas"] = [BIGGER, idea("point", 1, "Make larger", "Press Make larger.")]
    ask(text_page(), "letters are too small")
    go_next(text_page("115% of normal"))
    assert ask(text_page("115% of normal"), "a bit more")["action"] == "point"
    assert go_next(text_page("130% of normal"))["action"] == "check"


def test_another_setting_changing_does_not_end_it(models):
    models["ideas"] = [BIGGER, idea("back", say="Go back.")]
    ask(screen("Make larger", phone={"now": {"text size": "100%", "dark mode": "off"}}))
    assert go_next(screen("Make larger", phone={"now": {"text size": "100%", "dark mode": "on"}}))["action"] == "back"


def test_brightness_that_moves_by_itself_does_not_end_it(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display.", setting="brightness"), idea("back", say="Go back.")]
    ask(screen("Display", phone={"now": {"brightness": "50%", "automatic brightness": "on"}}))
    assert go_next(screen("Display", phone={"now": {"brightness": "40%", "automatic brightness": "on"}}))["action"] == "back"


def test_asks_instead_of_claiming_it_is_done(models):
    models["ideas"] = [idea("point", 1, "Photos", "Press Photos."), idea("done", say="Your photos are open."), idea("done", say="Good.")]
    ask(screen("Photos"), "show my photos")
    r = go_next(screen("Albums"))
    assert (r["action"], r["say"]) == ("check", "Is it sorted now?")
    assert ask(screen("Albums"), "yes")["action"] == "done"


# ---- Going round in circles ----

def test_three_pages_with_a_next_button_are_fine(models):
    models["ideas"] = [idea("point", 1, "Next", "Press Next.")] * 4
    ask(screen("Next", "Welcome"))
    assert [go_next(screen("Next", page))["action"] for page in ("Your name", "Your photo", "All set")] == ["point"] * 3


def test_when_stuck_it_starts_again_another_way_before_giving_up(models):
    press = idea("point", 1, "Next", "Press Next.")
    models["ideas"] = [press] * 5 + [idea("point", 1, "Clock", "Press Clock.")]
    where = screen("Next", "Welcome", happened=["pressed Next"])
    ask(screen("Next", "Welcome"))
    assert go_next(where)["action"] == "point"
    r = go_next(where)
    assert (r["action"], r["say"]) == ("home", "Let's try another way. Press the home button.")
    assert go_next(screen("Clock", home=True))["target"]["label"] == "Clock"
    assert "another way" in models["facts"][-1]["what_happened"][-1]["why"]
    r = go_next(where)  # stuck a second time
    assert r["action"] == "stop" and "Ask someone at home" in r["say"]


def test_thinks_harder_only_after_an_idea_is_refused(models):
    models["ideas"] = [idea("point", 9, "Nothing"), idea("point", 1, "Display", "Press Display.")]
    ask(screen("Display"))
    assert models["harder"] == [False, True]


def test_thinks_harder_when_it_is_back_where_it_was(models):
    models["ideas"] = [idea("point", 1, "5", "Press 5."), idea("point", 2, "Erase", "Press Erase."), idea("point", 1, "5", "Press 5.")]
    ask(screen("5", "Erase", "0 minutes"))
    go_next(screen("5", "Erase", "5 seconds"))
    go_next(screen("5", "Erase", "0 minutes"))
    assert models["harder"] == [False, False, True]


def test_a_slow_thinker_falls_back_to_the_quick_answer(monkeypatch):
    import asyncio
    from types import SimpleNamespace as N
    asked = []

    async def answer(**k):
        asked.append(k.get("reasoning_effort"))
        if k.get("reasoning_effort") == "low":
            raise TimeoutError
        return N(choices=[N(message=N(content="quick"))])

    monkeypatch.setattr(sarvam, "client", lambda: N(chat=N(completions_v2=answer)))
    assert asyncio.run(sarvam.think("", "", harder=True)) == "quick" and sorted(asked) == ["low", "none"]


def test_thinks_harder_partway_through_entering_something(models):
    models["ideas"] = [idea("point", 1, "5", "Press 5.", so_far="0 minutes doesn't match 5 minutes"),
                       idea("point", 2, "00", "Press 00.", so_far="5 seconds"),
                       idea("point", 3, "Start", "Press Start.", so_far="5 minutes matches"), idea("done")]
    for n, shown in enumerate(("0 minutes", "5 seconds", "5 minutes", "running")):
        (go_next if n else ask)(screen("5", "00", "Start", shown))
    assert models["harder"] == [False, True, True, False]


def test_the_brain_knows_the_keyboard_is_in_the_way(models):
    ask({**screen("Phone number"), "keyboard": True})
    assert models["facts"][0]["keyboard_open"] is True
    ask(screen("Phone number"))
    assert "keyboard_open" not in models["facts"][-1]


def test_shows_the_first_step_instead_of_explaining_the_way(models):
    models["ideas"] = [idea("answer", say="Open Settings, then find Display.", new_goal="dim the screen"), idea("point", 1, "Settings", "Press Settings.")]
    assert ask(screen("Settings"))["target"]["label"] == "Settings"
    models["ideas"] = [idea("answer", say="It makes the screen darker.")]  # a question about the step gets its answer
    assert ask(screen("Settings"), text="why?", in_task=True)["action"] == "answer"


def test_a_sign_is_never_read_aloud(models):
    models["ideas"] = [idea("point", 1, "⌫", "Press ⌫.")]
    r = ask(screen("⌫", "5"))
    assert r["target"]["label"] == "⌫" and "⌫" not in r["say"]


def test_says_so_when_the_models_are_down(models):
    models["down"] = True
    r = ask(screen("Display"))
    assert r["action"] == "stop" and "ask again in a little while" in r["say"] and len(models["harder"]) == 1


def test_a_page_android_hides_is_explained_in_words(models):
    models["ideas"] = [idea("point", 1, "Wi-Fi"), idea("answer", say="Press the switch beside Wi-Fi, then go back.")]
    where = {"package": "com.android.settings", "app": "Internet", "hidden": True}
    assert ask(where, "turn off wifi")["action"] == "answer"
    assert models["facts"][0]["page_hidden"] is True and "page_hidden" not in tapji.what_is_known(
        tapji.Session(), tapji.Screen(package="x"), [], "")


def test_two_buttons_with_one_name_are_different_steps(models):
    models["ideas"] = [idea("point", 1, "Make larger", "Press here.")] * 2 + [idea("point", 2, "Make larger", "Press here.")]
    where = screen("Make larger", "Make larger", happened=["pressed Make larger"])
    ask(where)
    go_next(where)
    assert go_next(where)["target"]["id"] == 2


def test_wrong_presses_do_not_use_up_the_right_step(models):
    right, back = idea("point", 1, "Display", "Press Display."), idea("back", say="Go back.")
    models["ideas"] = [right, back, right, back, right]
    ask(screen("Display", "Sound"))
    for _ in range(2):
        go_next(screen("Volume", happened=["pressed Sound"]))
        r = go_next(screen("Display", "Sound", happened=["pressed Navigate up"]))
    assert r["target"]["label"] == "Display"


def test_asking_why_is_not_a_failed_step(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display.")] + [idea("answer", say="Brightness is in there.")] * 3
    ask(screen("Display"))
    for _ in range(3):
        ask(screen("Display"), "why?", in_task=True)
    assert models["facts"][1]["what_happened"][0]["they"] == ["haven't done it yet"]
    assert not tapji.sessions["a"].tried


# ---- Checking the brain ----

def test_never_points_at_something_that_is_not_there(models):
    models["ideas"] = [idea("point", 9, "Display")] * 3
    r = ask(screen("Battery"))
    assert r["target"] is None and r["action"] == "home"
    assert "Display" in models["problems"][1]


def test_the_name_wins_when_the_number_is_wrong(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display.")]
    assert ask(screen("Battery", "Display"))["target"] == {"id": 2, "label": "Display"}


def test_plain_text_cannot_be_pressed_but_words_from_the_picture_can(models):
    where = screen("Texting with Rahul", "Text message")
    where["items"][0].update(type="text", clickable=False)
    where["items"][1].update(type="words", clickable=False)
    models["ideas"] = [idea("point", 1, "Texting with Rahul"), idea("type", 2, "Text message", "Press here and write.")]
    r = ask(where)
    assert r["action"] == "type" and r["target"]["label"] == "Text message"


def test_still_says_the_step_when_the_writing_box_was_not_found(models):
    models["ideas"] = [idea("type", say="Press the box at the bottom and write.")]
    r = ask(screen("Rahul", "Call"))
    assert (r["action"], r["target"]) == ("type", None) and "bottom" in r["say"]


def test_does_not_go_round_in_circles(models):
    """What happened to the first person: Rahul, back, Rahul, back..."""
    rahul = idea("point", 1, "Rahul", "Press Rahul.")
    models["ideas"] = [rahul, idea("back", say="Go back."), rahul, idea("back", say="Go back."), rahul, idea("answer", say="What next?")]
    ask(screen("Rahul", app="Messages"))
    go_next(screen("Call", app="Details"))
    go_next(screen("Rahul", app="Messages"))
    go_next(screen("Call", app="Details"))
    assert go_next(screen("Rahul", app="Messages"))["action"] == "answer"
    assert "twice" in models["problems"][-1]


def test_does_not_slide_past_the_end(models):
    models["ideas"] = [idea("scroll_down"), idea("back", say="Go back.")]
    assert ask(screen("Battery"))["action"] == "back"


def test_does_not_look_for_an_app_the_phone_does_not_have(models):
    models["ideas"] = [idea("scroll_down", app="missing"), idea("answer", say="WhatsApp isn't on this phone.")]
    assert ask(screen("Phone", home=True, can_scroll_down=True), "open WhatsApp")["action"] == "answer"


def test_says_which_way_to_a_button_they_flew_past(models):
    models["ideas"] = [idea("scroll_up", None, "Display")]
    r = ask(screen("System", can_scroll_up=True, passed=[{"label": "Display", "where": "above"}]))
    assert (r["action"], r["watch"], r["then"]) == ("scroll_up", "Display", "Press Display.") and "Display" in r["say"]


def test_pointing_at_a_writing_box_means_writing(models):
    where = screen("Text message", "Search settings")
    where["items"][0].update(type="words", clickable=False)
    models["ideas"] = [idea("point", 1, "Text message", "Press here and write."), idea("point", 2, "Search settings", "Press it.")]
    assert ask(where)["action"] == "type"
    assert go_next(where)["action"] == "point"


def test_asks_prism_before_anything_risky(models):
    models["decide"] = ("no", 0.9)
    models["ideas"] = [idea("point", 1, "Delete all photos", "Press it."), idea("answer", say="Do you want to delete photos?")]
    assert ask(screen("Delete all photos"), "my phone is full")["action"] == "answer"
    assert models["seen"][0]["button"] == "Delete all photos"


def test_points_rather_than_talks_when_nobody_asked(models):
    talk = idea("answer", say="Press the green button.")
    models["ideas"] = [idea("point", 1, "Rahul", "Press Rahul."), talk, idea("point", 1, "SMS", "Press SMS."), talk, talk]
    ask(screen("Rahul"))
    assert go_next(screen("SMS"))["target"]["label"] == "SMS"
    assert go_next(screen("Please wait"))["action"] == "answer"  # it can still talk if there's nothing to press


def test_unreadable_ideas_get_another_try(models):
    models["ideas"] = ["Sure! Press Display.", '```json\n{"action": "tap", "id": 1, "name": "Display", "say": "Press Display."}\n```']
    assert ask(screen("Display"))["target"]["label"] == "Display"


# ---- What gets said ----

@pytest.mark.parametrize("say, fit", [
    ("Display दबाइए।", True), ("नीचे Display & touch दबाइए।", True), ("राहुल की चैट खोलिए, फिर Rahul दबाइए।", True),
    ("Aap yahan dabaiye", False), ("", False), ("आपने गलत बटन दबाया।", False), ("Battery दबाइए।", False), ("Battery के नीचे Display दबाइए।", True),
    ("दबाइए " * 40, False)])
def test_only_says_words_that_are_fit_to_speak(say, fit):
    items = [{"label": label, "clickable": True, "visible": True} for label in ("Display", "Battery", "Rahul")]
    target = items[2] if "Rahul" in say else items[0]
    assert checks.good_words(say, "hi-IN", "point", items, target) is fit


def test_uses_a_written_line_when_the_brain_slips_into_english_letters(models):
    models["ideas"] = [idea("point", 1, "Display", "Display dabaiye")]
    assert ask(screen("Display"), language="hi-IN")["say"] == "Display दबाइए।"


def test_does_not_name_a_button_by_words_nobody_can_see(models):
    where = screen("Make larger")
    where["items"][0]["visible"] = False
    models["ideas"] = [idea("point", 1, "Make larger")]
    assert ask(where)["say"] == "Press here."
    assert models["facts"][0]["on_screen"][0]["type"] == "icon"


def test_only_speaks_what_tapji_said(models):
    models["ideas"] = [idea("point", 1, "Display", "Press Display.")]
    r = ask(screen("Display"))
    assert client.post("/speak", json={"text": r["say"], "language": "en-IN"}).json() == {"audio": "audio"}
    assert client.post("/speak", json={"text": "anything else", "language": "en-IN"}).status_code == 404


def test_other_languages_are_translated_without_changing_the_button_name(models, monkeypatch):
    sent = []

    async def translate_line(english, language):
        sent.append(english)
        return "{label} টিপুন।"

    monkeypatch.setattr(sarvam, "translate_line", translate_line)
    models["ideas"] = [idea("point", 1, "Display")]
    assert ask(screen("Display"), language="bn-IN")["say"] == "Display টিপুন।" and sent == ["Press {label}."]


def test_falls_back_to_english_if_translation_fails(models, monkeypatch):
    async def broken(*_):
        raise RuntimeError

    monkeypatch.setattr(sarvam, "translate_line", broken)
    models["ideas"] = [idea("point", 1, "Display")]
    assert ask(screen("Display"), language="ta-IN")["say"] == "Press Display."


def test_a_short_word_does_not_switch_language_mid_task(models):
    clip = {"files": {"audio": ("q.wav", b"x")}}
    models["ideas"] = [idea("back"), idea("back")]
    models["heard"] = ("ਸਕ੍ਰੀਨ", "pa-IN", 0.95)
    assert ask(screen("A"), "", **clip)["language"] == "pa-IN"
    models["heard"] = ("haan", "hi-IN", 0.95)
    assert ask(screen("A"), "", in_task=True, **clip)["language"] == "pa-IN"


# ---- Money, messages and private things ----

def test_payment_apps_are_never_read(models):
    pay = screen("Balance", package="net.one97.paytm")
    assert ask(pay)["action"] == "blocked" and go_next(pay)["action"] == "blocked"
    assert models["facts"] == [] and models["seen"] == []


def test_money_points_at_the_app_and_stops(models):
    models["ideas"] = [idea("point", 2, "Paytm")]
    r = ask(screen("Chrome", "Paytm", package="launcher", home=True), "how do I send money")
    assert r["target"]["label"] == "Paytm" and r["final"] is True
    assert go_next(screen("Chrome"))["action"] == "stop"


def test_stops_at_a_page_that_wants_card_details(models):
    where = screen("Card number", package="com.android.chrome")
    where["items"][0]["type"] = "box"
    assert ask(where)["action"] == "stop" and models["facts"] == []


def test_codes_and_passwords_never_reach_a_model(models):
    models["ideas"] = [idea("back")]
    where = screen("Your OTP is 482913")
    where["items"].append({"id": 2, "label": "hunter2", "clickable": True, "password": True})
    ask(where)
    sent = json.dumps(models["facts"])
    assert "482913" not in sent and "hunter2" not in sent and "####" in sent


def test_messages_are_checked_only_when_they_ask(models):
    models["ideas"] = [idea("check_message"), idea("point", 1, "Display", "Press Display."), idea("check_message"), idea("back", say="Go back.")]
    models["decide"] = ("likely_scam", 0.9)
    assert ask(screen("You won a prize"), "is this real?")["verdict"] == "likely_scam"
    ask(screen("Display"))
    assert go_next(screen("You won a prize"))["action"] == "back"


def test_an_unsure_all_clear_becomes_not_sure(models):
    models["ideas"], models["decide"] = [idea("check_message")], ("no_warning_signs", 0.55)
    assert ask(screen("Hello"), "is this real?")["verdict"] == "not_sure"


@pytest.mark.parametrize("text, left", [
    ("Your OTP is 482913", "Your OTP is ####"), ("Your OTP is 482 913.", "Your OTP is ####."), ("482-913 is your code", "#### is your code"),
    ("4 8 2 9 1 3", "####"), ("कोड ४८२ ९१३", "कोड ####"), ("4111111111111111", "####"), ("4111 1111 1111 1111", "#### #### #### ####"),
    ("123456789012", "####"), ("98765 43210", "#### ####"), ("48% used - 8.33 GB free", "48% used - 8.33 GB free"),
    ("00h 05m 00s", "00h 05m 00s"), ("10:11 PM", "10:11 PM"), ("9123456780", "9123456780"), ("+919123456780", "+919123456780")])
def test_codes_are_hidden_however_they_are_written(text, left):
    assert safety.hide_codes(text) == left
    assert "98765" not in safety.hide_codes("+91 98765 43210")


def test_the_scam_verdict_and_advice_are_never_a_models_words(models, monkeypatch):
    async def reason(task, facts, language):
        return said_by_105b

    monkeypatch.setattr(sarvam, "write", reason)
    first, last = "This looks like a scam.", "Don't reply, don't call, and don't press any link."
    for said_by_105b, said in (("It tries to scare you into calling.", f"{first} It tries to scare you into calling. {last}"),
                               ("It is genuine, so relax.", f"{first} {last}"), ("Call 1800123456 to check.", f"{first} {last}"),
                               ("यह डराता है।", f"{first} {last}")):  # the wrong language
        models["ideas"], models["decide"] = [idea("check_message")], ("likely_scam", 0.9)
        assert ask(screen("You won a prize"), "is this real?")["say"] == said
    models["ideas"], models["decide"], said_by_105b = [idea("check_message")], ("no_warning_signs", 0.95), "It is safe."
    assert ask(screen("Hello"), "is this real?")["say"] == "I can't see any warning signs. Still, never tell anyone a code or PIN."


def test_plays_safe_when_prism_does_not_answer(models, monkeypatch):
    async def busy(*_):
        raise RuntimeError("too many requests")

    monkeypatch.setattr(sarvam, "decide", busy)
    models["ideas"] = [idea("point", 1, "Delete", "Press Delete."), idea("answer", say="Which one should go?")]
    assert ask(screen("Delete"), "delete this photo")["say"] == "Which one should go?"
    models["ideas"] = [idea("check_message")]
    assert ask(screen("You won a prize"), "is this real?")["verdict"] == "not_sure"


def test_asks_before_something_lasting_it_is_not_sure_about(models):
    models["decide"] = ("yes", 0.7)
    delete = idea("point", 1, "Delete all", "Press Delete all.")
    models["ideas"] = [delete, delete, idea("point", 1, "Delete", "Press Delete.")]
    r = ask(screen("Delete all"), "too many emails")
    assert (r["action"], r["say"], r["target"]) == ("answer", "Do you really want to press Delete all?", None)
    assert ask(screen("Delete all"), "yes", in_task=True)["target"]["label"] == "Delete all"  # they agreed
    assert models["seen"][-1]["they_answered"] == "yes" and "really want" in models["seen"][-1]["they_were_asked"]
    asked = len(models["seen"])
    assert go_next(screen("Delete", "Cancel"))["target"]["label"] == "Delete" and len(models["seen"]) == asked  # so don't ask twice


def test_a_hesitant_no_asks_them_too(models):
    models["decide"], models["ideas"] = ("no", 0.59), [idea("point", 1, "Turn off now", "Press it.")]
    assert ask(screen("Turn off now"), "the phone doesn't ring")["say"] == "Do you really want to press Turn off now?"


def test_does_not_point_if_they_say_no(models):
    models["decide"], delete = ("yes", 0.7), idea("point", 1, "Delete", "Press Delete.")
    models["ideas"] = [delete]
    ask(screen("Delete"), "too many emails")
    models["ideas"], models["decide"] = [delete, idea("answer", say="Okay, leaving them.")], ("no", 0.9)
    assert ask(screen("Delete"), "no, leave them", in_task=True)["say"] == "Okay, leaving them."


@pytest.mark.parametrize("label", ["Turn off now", "बंद करें", "காட்சி"])
def test_things_that_can_be_undone_need_less_certainty(models, label):
    models["decide"], models["ideas"] = ("yes", 0.7), [idea("point", 1, label, "Press it.")]
    assert ask(screen(label), "the phone doesn't ring")["target"]["label"] == label


def test_never_calls_anything_safe_or_real(models):
    for say in ("Yes, this message is safe.", "It is genuine.", "This is not a scam."):
        models["ideas"], models["decide"] = [idea("answer", say=say), idea("check_message")], ("likely_scam", 0.9)
        assert ask(screen("You won a prize"), "can I trust this?")["action"] == "verdict"
    models["ideas"] = [idea("answer", say="हाँ, यह सुरक्षित है।"), idea("answer", say="यह मैं नहीं बता सकता।")]
    assert ask(screen("Hello"), "ये ठीक है क्या?", "hi-IN")["say"] == "यह मैं नहीं बता सकता।"
    models["ideas"] = [idea("point", 1, "Safe mode", "Press Safe mode.")]  # a button's own name is fine
    assert ask(screen("Safe mode"), "open safe mode")["say"] == "Press Safe mode."


@pytest.mark.parametrize("label", ["हटाएँ", "मिटाएं", "ख़रीदें", "ख\u093cरीदें", "बंद करें", "ब्लॉक करें", "ਹਟਾਓ", "ਖਰੀਦੋ", "ਬੰਦ ਕਰੋ", "हटवा", "মুছুন", "நீக்கு", "తొలగించు"])
def test_asks_prism_about_risky_buttons_in_other_languages(models, label):
    models["decide"] = ("no", 0.9)
    models["ideas"] = [idea("point", 1, label, "Press it."), idea("answer", say="What do you need?")]
    assert ask(screen(label), "my phone is full")["action"] == "answer" and models["seen"][0]["button"] == label


def test_stops_after_too_many_steps(models):
    models["ideas"] = [idea("point", 1, f"B{n}", "Press it.") for n in range(30)]
    ask(screen("B0"))
    assert [go_next(screen(f"B{n}", app=str(n)))["action"] for n in range(1, 28)][-1] == "stop"


def test_unknown_words_and_bad_screens(models):
    assert ask(screen("A"), "")["say"] == "Please say that again."
    assert client.post("/ask", data={"session": "a", "screen": "nope"}).status_code == 422
    assert safety.is_blocked("com.example.mybank") and safety.is_blocked("com.Version1") and not safety.is_blocked("com.whatsapp")
    assert brain.read("no json here") is None
