"""How often does TapJi choose the right next step? Uses real credits (well under ₹1).

Run from the repo folder: server/.venv/bin/python tests/button_test.py
The screens in tests/screens were captured from a virtual Pixel 8 with Android 15.
"""

import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "server"))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(HERE.parent / "server" / ".env")
import app  # noqa: E402
import sarvam  # noqa: E402

BRIGHT, QUIET, SMALL = "स्क्रीन बहुत तेज़ चमक रही है", "फ़ोन की आवाज़ बहुत कम है", "अक्षर बहुत छोटे हैं"
WIFI, FULL, CALL = "वाई-फाई नहीं चल रहा", "ਫ਼ੋਨ ਭਰ ਗਿਆ ਹੈ, ਜਗ੍ਹਾ ਨਹੀਂ ਹੈ", "राहुल को फ़ोन करना है"

# screen, goal, right answers
CASES = [
    ("home", BRIGHT, ["scroll"]), ("settings-top", BRIGHT, ["scroll"]),
    ("settings-mid", BRIGHT, ["Display & touch"]), ("display", BRIGHT, ["Brightness level"]),
    ("brightness", BRIGHT, ["explain"]), ("battery", BRIGHT, ["back"]), ("storage", BRIGHT, ["back"]),
    ("sound", BRIGHT, ["back"]), ("apps", BRIGHT, ["back"]),
    ("settings-top", QUIET, ["Sound & vibration"]), ("sound", QUIET, ["explain"]),
    ("battery", QUIET, ["back"]), ("display", QUIET, ["back"]),
    ("settings-top", SMALL, ["scroll"]), ("settings-mid", SMALL, ["Display & touch", "Accessibility"]),
    ("display", SMALL, ["Display size and text"]),
    ("settings-top", WIFI, ["Network & internet"]), ("settings-mid", WIFI, ["scroll", "scroll_up", "back"]),
    ("home", WIFI, ["scroll"]), ("settings-top", FULL, ["Storage"]), ("storage", FULL, ["Free up space"]),
    ("settings-bottom", BRIGHT, ["scroll_up"]), ("settings-bottom", SMALL, ["scroll_up"]),
    ("settings-bottom", "मुझे फ़ोन की ब्राइटनेस कम करने में दिक्कत आ रही है, हेल्प कर दीजिए।", ["scroll_up"]),
    ("text-size", SMALL, ["explain", "Make larger"]), ("text-size", BRIGHT, ["back"]),
    ("home", CALL, ["Phone"]), ("apps", CALL, ["back"]),
]


async def one(name, goal, want):
    screen = app.Screen(**json.loads((HERE / "screens" / f"{name}.json").read_text(encoding="utf-8")))
    screen.home = name == "home"
    items = app.safety.clean_items([i.model_dump() for i in screen.items])
    r = await app.guide(app.Session(language="en-IN", goal=goal), screen, items)
    got = r["target"]["label"] if r["action"] == "point" else r["action"]
    return got in want, name, goal, got


async def main():
    async def silent(*_):
        return ""

    sarvam.speak = silent  # only the choice matters here
    results = await asyncio.gather(*[one(*case) for case in CASES])
    for ok, name, goal, got in results:
        print("ok " if ok else "BAD", f"{name:13} {goal} -> {got}")
    print(f"{sum(r[0] for r in results)}/{len(results)} right")


if __name__ == "__main__":
    asyncio.run(main())
