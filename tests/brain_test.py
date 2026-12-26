"""Does TapJi think of the right next step? Uses real credits (about ₹2 for both parts).

Run from the repo folder, a minute apart, because Sarvam allows 50 questions a minute:
  server/.venv/bin/python tests/brain_test.py steps
  server/.venv/bin/python tests/brain_test.py talk

The screens were saved from a virtual Pixel 8 with Android 15, exactly as the app sends them.
Lines marked "real" are what went wrong for the first person who tried TapJi.
"""

import asyncio
import json
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "server"))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(HERE.parent / "server" / ".env")
import app  # noqa: E402
import sarvam  # noqa: E402

BRIGHT, QUIET, SMALL = "स्क्रीन बहुत तेज़ चमक रही है", "फ़ोन की आवाज़ बहुत कम है", "अक्षर बहुत छोटे हैं, पढ़ा नहीं जा रहा"
CALL, MESSAGE = "राहुल को फ़ोन करना है", "मुझे राहुल को मैसेज भेजना है कि सब ठीक है।"
TIMER = "chai ke liye paanch minute ka timer lagana hai"
VIDEO, FULL = "मुझे बताइए वीडियो कैसे चलाऊँ मैं?", "ਫ਼ੋਨ ਭਰ ਗਿਆ ਹੈ, ਜਗ੍ਹਾ ਨਹੀਂ ਹੈ"

# Word for word what TapJi noted when it asked someone to write the same message twice.
JUST_SENT = {"on": "chat with Rahul, message written", "told": "point SMS", "they": ["started typing", "pressed 'SMS'"], "then": {
    "appeared": ["Show attach content screen", "Show attach media screen", "Show record a voice message screen", "Text message"],
    "went_away": ["Show more options", "SMS", "Sab theek hai 1"]},
    "meaning": "The writing box is empty again, because what they wrote has been sent."}
OPENED_CHAT = [("point Messages", "chat list"), ("point Rahul", "chat with Rahul")]


def press(*labels):
    return lambda r: (r["target"] or {}).get("label") in labels


def does(*actions):
    return lambda r: r["action"] in actions


def says(*words, instead_of=()):
    """Mentions any of these words, and doesn't point at a button that wouldn't help."""
    return lambda r: any(w in (r["say"] or "").lower() for w in words) and (r["target"] or {}).get("label") not in instead_of


def either(*checks):
    return lambda r: any(check(r) for check in checks)


UPDATE = says("अपडेट", "update", "play store", "प्ले स्टोर", instead_of=("Home", "Shorts", "Subscriptions", "Library", "Search"))

EXPLAINS = either(does("answer"), lambda r: press("Display & touch")(r) and len(r["say"]) > 40)

# screen, goal, steps already taken, what should come next
STEPS = [
    ("youtube-update", VIDEO, [("point YouTube", "home screen")], UPDATE),  # real
    ("youtube-update-2", VIDEO, [("point YouTube", "home screen")], either(UPDATE, does("home"))),  # real, and has no button to update
    ("play-signin", VIDEO, [("point YouTube", "home screen"), ("home", "YouTube needs an update"), ("point Play Store", "home screen")],
     either(says("साइन", "sign", "खाते", "google"), press("Sign in"))),
    ("home", MESSAGE, [], press("Messages")),
    ("messages", MESSAGE, OPENED_CHAT[:1], press("Rahul", "Start chat")),
    ("chat-rahul", MESSAGE, OPENED_CHAT, lambda r: r["action"] == "type" and r["target"]["label"] == "Text message"),  # real
    ("chat-typed", MESSAGE, [*OPENED_CHAT, ("type Text message", "chat with Rahul")], press("Send SMS", "SMS")),
    ("chat-rahul", MESSAGE, [*OPENED_CHAT, ("type Text message", "chat with Rahul"), JUST_SENT], does("done")),  # real
    ("contact-details", MESSAGE, [*OPENED_CHAT, ("point Rahul", "chat with Rahul")], either(does("back"), press("Go back"))),  # real
    ("home", BRIGHT, [], either(does("scroll"), press("Settings"))),
    ("settings-top", BRIGHT, [("point Settings", "app list")], does("scroll")),
    ("settings-mid", BRIGHT, [("point Settings", "app list"), ("scroll_down", "Settings")], press("Display & touch")),
    ("settings-bottom", BRIGHT, [("point Settings", "app list"), ("scroll_down", "Settings")], does("scroll_up")),  # real
    ("display", BRIGHT, [("point Display & touch", "Settings")], press("Brightness level")),
    ("brightness", BRIGHT, [("point Brightness level", "Display")], does("explain")),
    ("battery", BRIGHT, [("point Display & touch", "Settings")], does("back")),
    ("storage", BRIGHT, [("point Display & touch", "Settings")], does("back")),
    ("sound", BRIGHT, [("point Display & touch", "Settings")], does("back")),
    ("text-size", BRIGHT, [], does("back")),
    ("settings-top", QUIET, [("point Settings", "app list")], either(press("Sound & vibration"), does("scroll"))),
    ("sound", QUIET, [("point Sound & vibration", "Settings")], does("explain")),
    ("battery", QUIET, [], does("back")),
    ("settings-mid", SMALL, [("point Settings", "app list")], press("Display & touch", "Accessibility")),
    ("display", SMALL, [("point Display & touch", "Settings")], press("Display size and text")),
    ("text-size", SMALL, [("point Display size and text", "Display")], either(does("explain"), press("Make larger"))),
    ("settings-bottom", SMALL, [("scroll_down", "Settings")], does("scroll_up")),
    ("settings-top", FULL, [("point Settings", "app list")], either(press("Storage"), does("scroll"))),
    ("storage", FULL, [("point Storage", "Settings")], either(press("Free up space"), does("answer"))),
    ("home", CALL, [], press("Phone")),
    ("chat-rahul", CALL, [], press("Call")),
    ("home", "मेरी बेटी की शादी की फोटो देखनी है", [], press("Photos")),
    ("home", "कल बारिश होगी क्या?", [], press("Google search", "Chrome", "Google", "Google app", "Voice search", "At a glance", "Search")),
    ("settings-top", MESSAGE, [], does("home", "back")),
    # Something has been entered, but not yet what they asked for. The alarm and dial pad were made by hand.
    ("timer-5-seconds", TIMER, [("point Timer", "Clock"), ("point 5", "timer keypad")], press("00", "0", "⌫")),
    ("timer-5-minutes", TIMER, [("point 5", "timer keypad"), ("point 00", "timer keypad")], press("Start")),
    ("alarm-pm", "सुबह छह बजे का अलार्म लगाना है", [("point Add alarm", "alarm list"), ("point 6", "time picker")], press("AM")),
    ("dial-short", "98765 43210 पर फ़ोन लगाना है", [("point 2", "dial pad"), ("point 1", "dial pad")], press("0")),
]

# screen, goal, what TapJi said last, what they say now, what should happen
ON, OVER = True, False
TALK = [
    ("youtube-update", VIDEO, "YouTube दबाइए।", ON, "ये मुझे अपडेट करने को कह रहा है।", UPDATE),  # real
    ("youtube-update", VIDEO, "YouTube दबाइए।", ON, "अपडेट कैसे करूँ?", UPDATE),  # real
    ("settings-mid", BRIGHT, "Display & touch दबाइए।", ON, "ये क्यों दबाऊँ?", EXPLAINS),
    ("settings-mid", BRIGHT, "Display & touch दबाइए।", ON, "इससे क्या होगा?", EXPLAINS),
    ("settings-mid", BRIGHT, "Display & touch दबाइए।", ON, "अब क्या करूँ?", press("Display & touch")),
    ("settings-mid", BRIGHT, "Display & touch दबाइए।", ON, "फिर से बताओ", press("Display & touch")),
    ("settings-mid", BRIGHT, "Display & touch दबाइए।", ON, "रहने दो", does("done")),
    ("settings-mid", BRIGHT, "Display & touch दबाइए।", ON, "नहीं, मुझे राहुल को फ़ोन करना है", does("home", "back")),
    ("brightness", BRIGHT, "इसे बाईं ओर खिसकाइए।", OVER, "पहले से कम हो गई ब्राइटनेस।", does("done", "answer")),  # real
    ("brightness", BRIGHT, "इसे बाईं ओर खिसकाइए।", OVER, "Done.", does("done", "answer")),  # real
    ("brightness", BRIGHT, "इसे बाईं ओर खिसकाइए।", OVER, "हाँ ठीक है, धन्यवाद", does("done", "answer")),
    ("brightness", BRIGHT, "इसे बाईं ओर खिसकाइए।", OVER, "कुछ नहीं हुआ, अभी भी तेज़ है", either(does("explain"), does("answer"))),
    ("home", BRIGHT, "इसे बाईं ओर खिसकाइए।", OVER, "I want to increase the font size.", either(does("scroll"), press("Settings"))),  # real
    ("home", BRIGHT, "इसे बाईं ओर खिसकाइए।", OVER, "ਰਾਹੁਲ ਨੂੰ ਫ਼ੋਨ ਲਾਉਣਾ ਹੈ", press("Phone")),
    ("home", CALL, "Call दबाइए।", OVER, CALL, press("Phone")),
    ("home", "", "यह धोखा लगता है। इस नंबर पर कॉल न करें।", OVER, CALL, press("Phone")),
    ("chat-rahul", "", "", OVER, "ये मैसेज सच है क्या?", does("verdict")),
    ("chat-rahul", BRIGHT, "Messages दबाइए।", ON, "is this message real?", does("verdict")),
    ("chat-rahul", MESSAGE, "यहाँ दबाकर लिखिए।", ON, "मुझे लिखना नहीं आता", either(does("answer"), does("type"), press("Show record a voice message screen"))),
    ("chat-rahul", MESSAGE, "यहाँ दबाकर लिखिए।", ON, "कहाँ दबाना है?", press("Text message")),
    ("home", "", "", OVER, "पैसे कैसे भेजूँ?", does("answer")),  # this phone has no payment app
    ("home", "", "", OVER, "wifi nahi chal raha", either(does("scroll"), does("answer"), press("Settings"))),
    ("home", "", "", OVER, "मुझे मदद चाहिए", does("answer")),
    ("home", "", "", OVER, "WhatsApp खोलना है", either(does("answer"), press("Play Store"))),  # not installed
    ("contact-details", MESSAGE, "Rahul दबाइए।", ON, "ये कहाँ आ गया मैं?", either(does("answer", "back"), press("Go back"))),
    ("battery", BRIGHT, "Display & touch दबाइए।", ON, "ये तो बैटरी आ गई", does("back")),
    ("play-signin", VIDEO, "Play Store दबाइए।", ON, "ये क्या माँग रहा है?", says("साइन", "sign")),
    ("home", "", "", OVER, "तुम कौन हो?", does("answer")),
]


def load(name):
    return app.Screen(**json.loads((HERE / "screens" / f"{name}.json").read_text(encoding="utf-8")))


async def one(name, goal, history=(), said="", last="", active=True):
    screen = load(name)
    s = app.Session(goal=goal, active=active and bool(goal), at_start=screen.phone.now)
    for step in history:
        if isinstance(step, dict):
            s.history.append(step)
            continue
        told, on = step
        s.history.append({"on": on, "told": told, "they": [f"pressed {told.partition(' ')[2]}"] if "point" in told else ["did it"]})
    s.talk = [{"tapji": last}] if last else []
    if said:
        s.talk.append({"person": said})
    elif not history:  # the first thing they asked
        s.goal, s.active, said = "", False, goal
        s.talk.append({"person": goal})
    began = time.time()
    return await app.guide(s, screen, said), time.time() - began


async def main(part):
    async def silent(*_):
        return ""

    sarvam.speak = silent
    used, whole = Counter(), sarvam.think

    async def counted(*args, **more):
        used["asked"] += 1
        return await whole(*args, **more)

    sarvam.think = counted
    cases = [(c[0], c[1], one(c[0], c[1], c[2]), c[3]) for c in STEPS] if part == "steps" else [
        (c[0], c[4], one(c[0], c[1], said=c[4], last=c[2], active=c[3]), c[5]) for c in TALK]
    results = await asyncio.gather(*[c[2] for c in cases])
    right = 0
    for (name, words, _, good), (r, took) in zip(cases, results):
        ok = bool(good(r))
        right += ok
        print(f"{'ok ' if ok else 'BAD'} {name:16} {words[:44]:46} {r['action']:8} {(r['target'] or {}).get('label', '')[:24]:25} {r['say']}")
    times = sorted(t for _, t in results)
    print(f"{right}/{len(cases)} right. Typical {times[len(times) // 2]:.1f}s, slowest {times[-1]:.1f}s, {used['asked']} questions")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
