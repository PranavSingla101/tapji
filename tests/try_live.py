"""One real call to each Sarvam model. Uses a few paise of credit.

Run from the repo folder: server/.venv/bin/python tests/try_live.py
"""

import asyncio
import base64
import sys
from pathlib import Path

SERVER = Path(__file__).parent.parent / "server"
sys.path.insert(0, str(SERVER))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(SERVER / ".env")
import sarvam  # noqa: E402
from app import REQUESTS  # noqa: E402

ITEMS = [{"id": n, "label": label, "type": "button", "clickable": True}
         for n, label in enumerate(["Network & internet", "Apps", "Battery", "Display", "Sound"], 1)]


async def main():
    said = "स्क्रीन बहुत तेज़ चमक रही है"
    clip = await sarvam.speak(said, "hi-IN")
    print("Bulbul: made", len(clip), "characters of audio")
    text, language, sure = await sarvam.listen(base64.b64decode(clip))
    print("Saaras:", text, language, sure)
    kind = await sarvam.decide({"person_said": text}, "What does this person want?", REQUESTS)
    print("Prism:", kind)
    _, target, sure = await sarvam.pick(text, "Settings", ITEMS)
    print("Prism, next button:", target, sure)
    why = await sarvam.write("Explain why they should press Display.", {"goal": text}, "hi-IN")
    print("105B:", why)
    ok = language == "hi-IN" and kind[0] == "guide" and target and target["label"] == "Display" and why
    print("All four worked" if ok else "Something was not as expected")
    return 0 if ok else 1


sys.exit(asyncio.run(main()))
