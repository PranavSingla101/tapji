"""Does TapJi understand what people say during and after a task? Uses real credits (a few paise).

Run from the repo folder: server/.venv/bin/python tests/talk_test.py
The first three were really said by the first person to try it.
"""

import asyncio
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "server"))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(HERE.parent / "server" / ".env")
import app  # noqa: E402

GOAL = "मेरे को ब्राइटनेस कम करने में मदद कर दो।"
DURING = app.Session(goal=GOAL, last_said="Display & touch दबाइए।")
AFTER = app.Session(last_goal=GOAL, last_said="स्लाइडर को बाईं ओर खिसकाइए।")
FRESH = app.Session()

CALL = "राहुल को फ़ोन करना है"
CALLED = app.Session(last_goal=CALL, last_said="यहाँ दबाइए।")

WARNED = app.Session(last_said="यह एक धोखा लगता है, इसलिए इस नंबर पर कॉल न करें और न ही कोई जवाब दें।")

CALLING = app.Session(goal=CALL, last_said="यहाँ दबाइए।")

CALLED_2 = app.Session(last_goal=CALL, last_said="Call दबाइए।")

CASES = [
    (CALLED_2, "ਰਾਹੁਲ ਨੂੰ ਫ਼ੋਨ ਲਾਉਣਾ ਹੈ", "guide"), (CALLED_2, CALL, "guide"),
    # Saying the same thing again while it's still going
    (CALLING, "ਰਾਹੁਲ ਨੂੰ ਫ਼ੋਨ ਲਾਉਣਾ ਹੈ", "guide"), (CALLING, CALL, "guide"), (CALLING, "I want to call Rahul", "guide"),
    (DURING, "स्क्रीन बहुत तेज़ है", "guide"), (CALLING, "हो गया, फ़ोन लग गया", "finished"),
    # Right after a scam warning that says "don't call"
    (WARNED, CALL, "guide"), (WARNED, "ਰਾਹੁਲ ਨੂੰ ਫ਼ੋਨ ਲਾਉਣਾ ਹੈ", "guide"), (WARNED, "मुझे राहुल से बात करनी है", "guide"),
    (WARNED, "अक्षर बहुत छोटे हैं", "guide"), (WARNED, "और ये वाला मैसेज?", "check_message"),
    # Asking for the same thing again is a new request
    (CALLED, "ਰਾਹੁਲ ਨੂੰ ਫ਼ੋਨ ਲਾਉਣਾ ਹੈ", "guide"), (CALLED, CALL, "guide"), (CALLED, "Rahul ko call karna hai", "guide"),
    (AFTER, "स्क्रीन बहुत तेज़ चमक रही है", "guide"), (AFTER, "screen bahut bright hai", "guide"),
    (AFTER, "पहले से कम हो गई ब्राइटनेस।", "finished"), (AFTER, "पहले से कम हो गया।", "finished"), (AFTER, "Done.", "finished"),
    (AFTER, "हाँ ठीक है, धन्यवाद", "finished"), (AFTER, "ਹੋ ਗਿਆ, ਸ਼ੁਕਰੀਆ", "finished"), (DURING, "बस हो गया, अब ठीक दिख रहा है", "finished"),
    (AFTER, "I want to increase the font size.", "guide"), (AFTER, "अब आवाज़ भी बढ़ानी है", "guide"), (DURING, "नहीं, मुझे राहुल को फ़ोन करना है", "guide"),
    (FRESH, "अक्षर बहुत छोटे हैं, मुझसे पढ़ा नहीं जा रहा", "guide"), (FRESH, "मेरे को ब्राइटनेस कम करने में मदद कर दो।", "guide"),
    (FRESH, "ਫ਼ੋਨ ਦੀ ਆਵਾਜ਼ ਨਹੀਂ ਆ ਰਹੀ", "guide"), (FRESH, "wifi nahi chal raha", "guide"),
    (DURING, "ये क्यों दबाऊँ?", "why"), (DURING, "इससे क्या होगा?", "why"), (AFTER, "why did I have to do that?", "why"),
    (DURING, "अब क्या करूँ?", "next"), (DURING, "फिर से बताओ", "next"), (DURING, "where do I press?", "next"),
    (AFTER, "कुछ नहीं हुआ, अभी भी तेज़ है", "not_working"), (AFTER, "it didn't work", "not_working"), (DURING, "यहाँ तो कुछ नहीं हो रहा", "not_working"),
    (DURING, "रहने दो", "stop"), (DURING, "बंद करो", "stop"), (FRESH, "ये मैसेज सच है क्या?", "check_message"),
    (AFTER, "is this message real?", "check_message"), (FRESH, "पैसे कैसे भेजूँ?", "send_money"), (DURING, "Rahul ko 500 rupaye bhejne hai", "send_money"),
]


async def main():
    got = await asyncio.gather(*[app.what_they_mean(session, text) for session, text, _ in CASES])
    right = 0
    for (_, text, want), (kind, sure) in zip(CASES, got):
        if kind == "not_working" and want == "guide":
            kind = want  # both start guiding again from the screen they're on
        if kind != want:
            print(f"BAD {text} -> {kind} ({sure:.2f}), expected {want}")
        right += kind == want
    print(f"{right}/{len(CASES)} understood")


if __name__ == "__main__":
    asyncio.run(main())
