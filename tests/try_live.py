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
import brain  # noqa: E402
from app import VERDICTS  # noqa: E402

SCREEN = [{"id": n, "label": label, "type": "button", "visible": True, "checked": None, "x": 500, "y": n * 100}
          for n, label in enumerate(["Network & internet", "Apps", "Battery", "Display", "Sound"], 1)]


async def main():
    said = "स्क्रीन बहुत तेज़ चमक रही है"
    clip = await sarvam.speak(said, "hi-IN")
    print("Bulbul: made", len(clip), "characters of audio")
    text, language, sure = await sarvam.listen(base64.b64decode(clip))
    print("Saaras:", text, language, sure)
    idea = await brain.think({"they_just_said": text, "screen_name": "Settings", "on_screen": brain.view(SCREEN)}, "hi-IN")
    print("The brain, on Token Factory:", idea)
    verdict = await sarvam.decide({"text_on_screen": ["You won Rs 25 lakh. Send Rs 5,000 to claim."]}, "Is this a scam?", VERDICTS)
    print("Prism:", verdict)
    why = await sarvam.write("Say why this looks like a scam.", {"message": "You won Rs 25 lakh. Send Rs 5,000 to claim."}, "hi-IN")
    print("105B:", why)
    line = await sarvam.translate_line("Press {label}.", "ta-IN")
    print("Translate:", line)
    ok = language == "hi-IN" and idea and idea["name"] == "Display" and verdict[0] == "likely_scam" and why and line
    print("All six worked" if ok else "Something was not as expected")
    return 0 if ok else 1


sys.exit(asyncio.run(main()))
