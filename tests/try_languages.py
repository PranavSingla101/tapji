"""Every language, with the real models: hear the problem, choose the button, say the step.

Run from the repo folder: server/.venv/bin/python tests/try_languages.py
The question is a translated, computer-made voice, not a real person.
"""

import asyncio
import base64
import json
import sys
from pathlib import Path

import httpx

SERVER = Path(__file__).parent.parent / "server"
sys.path.insert(0, str(SERVER))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(SERVER / ".env")
import sarvam  # noqa: E402
from app import app  # noqa: E402
from lines import LANGUAGES  # noqa: E402

LABELS = ["Network & internet", "Apps", "Battery", "Display & touch", "Sound & vibration"]
SCREEN = json.dumps({"package": "com.android.settings", "app": "Settings", "items": [
    {"id": n, "label": label, "type": "button", "clickable": True} for n, label in enumerate(LABELS, 1)]})


async def one(http, language):
    said = "The phone screen is too bright."
    if language != "en-IN":
        said = await sarvam.translate_line(said, language)
    clip = base64.b64decode(await sarvam.speak(said, language))
    r = (await http.post("/ask", data={"session": language, "screen": SCREEN},
                         files={"audio": ("q.wav", clip, "audio/wav")})).json()
    sound = (await http.post("/speak", json={"text": r["say"], "language": language})).json()["audio"]
    ok = (r["language"] == language and (r["target"] or {}).get("label") == "Display & touch"
          and "Display & touch" in r["say"] and bool(sound))
    print("ok " if ok else "BAD", LANGUAGES[language], "|", said, "|", r["language"], "|", r["say"])
    return ok


async def main():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=40) as http:
        results = await asyncio.gather(*[one(http, language) for language in LANGUAGES])
    print(f"{sum(results)}/{len(results)} languages worked")


asyncio.run(main())
