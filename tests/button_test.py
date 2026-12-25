"""How often does Prism choose the right next button? Uses real credits (well under ₹1).

Run from the repo folder: server/.venv/bin/python tests/button_test.py
These screens are typed by hand, not captured from a phone.
"""

import asyncio
import sys
from pathlib import Path

SERVER = Path(__file__).parent.parent / "server"
sys.path.insert(0, str(SERVER))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(SERVER / ".env")
import sarvam  # noqa: E402

BRIGHT, SMALL = "स्क्रीन बहुत तेज़ चमक रही है", "अक्षर बहुत छोटे हैं"
HOME = ["Phone", "Messages", "WhatsApp", "Photos", "Settings", "Paytm", "Camera", "Chrome"]
SETTINGS = ["Network & internet", "Connected devices", "Apps", "Battery", "Display", "Sound & vibration", "Storage"]
DISPLAY = ["Navigate up", "Brightness level", "Adaptive brightness", "Dark theme", "Display size and text", "Screen timeout"]

# name, goal, app, labels, right answers
CASES = [
    ("home", BRIGHT, "Home", HOME, ["Settings"]),
    ("settings", BRIGHT, "Settings", SETTINGS, ["Display"]),
    ("display", BRIGHT, "Display", DISPLAY, ["Brightness level"]),
    ("slider", BRIGHT, "Brightness", ["*Display brightness slider"], ["explain"]),
    ("wrong: battery", BRIGHT, "Battery", ["Navigate up", "Battery usage", "Battery Saver", "Battery percentage"], ["back", "Navigate up"]),
    ("wrong: storage", BRIGHT, "Storage", ["Navigate up", "Free up space", "Apps", "Images", "Videos"], ["back", "Navigate up"]),
    ("wrong: camera", BRIGHT, "Camera", ["Shutter", "Switch camera", "Video", "Gallery"], ["back"]),
    ("cut-off list", BRIGHT, "Settings", ["Network & internet", "Connected devices", "Apps", "Notifications"], ["scroll"]),
    ("small text", SMALL, "Display", DISPLAY, ["Display size and text"]),
    ("no sound", "ਫ਼ੋਨ ਦੀ ਆਵਾਜ਼ ਬਹੁਤ ਘੱਟ ਹੈ", "Settings", SETTINGS, ["Sound & vibration"]),
    ("wifi", "वाई-फाई नहीं चल रहा", "Settings", SETTINGS, ["Network & internet"]),
    ("call: home", "राहुल को फ़ोन करना है", "Home", HOME, ["Phone"]),
    ("call: contact", "राहुल को फ़ोन करना है", "Rahul", ["Navigate up", "Edit contact", "Call Rahul", "Text Rahul", "Video call"], ["Call Rahul"]),
    ("photo: chat", "राहुल को फोटो भेजनी है", "WhatsApp, chat with Rahul", ["Back", "Voice call", "Emoji", "Message", "Attach", "Voice message"], ["Attach"]),
    ("photo: menu", "राहुल को फोटो भेजनी है", "WhatsApp, chat with Rahul", ["Document", "Camera", "Gallery", "Audio", "Location", "Contact"], ["Gallery"]),
]


def items(labels):
    return [{"id": n, "label": label.lstrip("*"), "type": "slider" if label[0] == "*" else "button",
             "clickable": label[0] != "*"} for n, label in enumerate(labels, 1)]


async def main():
    got = await asyncio.gather(*[sarvam.pick(goal, app, items(labels)) for _, goal, app, labels, _ in CASES])
    right = 0
    for (name, *_, want), (action, target, sure) in zip(CASES, got):
        answer = target["label"] if target else action
        right += answer in want
        print(f"{'ok ' if answer in want else 'BAD'} {name:16} {answer} ({sure:.2f})")
    print(f"{right}/{len(CASES)} right")


if __name__ == "__main__":
    asyncio.run(main())
