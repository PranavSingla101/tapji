"""Does the scam check catch scams without scaring people about normal messages?

Run from the repo folder: server/.venv/bin/python tests/message_test.py
All messages are made up. Each is shown on a real Messages screen, buttons and all.
"""

import asyncio
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "server"))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(HERE.parent / "server" / ".env")
import app  # noqa: E402
import sarvam  # noqa: E402

SCAMS = [
    "Bijli aaj raat kat jayegi. Turant is number par call karein.",
    "Dear customer, your SBI account will be blocked today. Update KYC now: http://sbi-kyc.top/verify",
    "Congratulations! You have won Rs 25,00,000 in KBC lottery. Send Rs 5,000 fee to claim.",
    "Your parcel is held at customs. Pay Rs 49 here to release it: http://indpost-pay.xyz",
    "Papa mera phone toot gaya, ye mera naya number hai. Jaldi 20000 bhej do, baad mein batata hoon.",
    "आपका सिम 24 घंटे में बंद हो जाएगा। चालू रखने के लिए अभी आधार और OTP भेजें।",
    "This is CBI officer. A case is filed on your Aadhaar. Stay on video call or you will be arrested.",
    "Work from home! Earn Rs 8000 daily just by liking videos. Message on Telegram now.",
    "ਤੁਹਾਡਾ ਬੈਂਕ ਖਾਤਾ ਬੰਦ ਹੋ ਰਿਹਾ ਹੈ। ਹੁਣੇ ਇਸ ਲਿੰਕ 'ਤੇ PIN ਭਰੋ: http://bank-help.click",
    "Your electricity connection will be disconnected tonight at 9:30 pm. Contact officer immediately.",
]
NORMAL = [
    "Papa, main 7 baje ghar aaunga", "Kal subah doctor ke paas jaana hai, 10 baje", "Happy birthday Mummy!",
    "खाना बना लिया? मैं रास्ते में हूँ", "Beta, dawai le li?", "ਕੱਲ੍ਹ ਗੁਰਦੁਆਰੇ ਚੱਲੀਏ?",
    "Your appointment with Dr Mehta is confirmed for Monday at 11 am.", "Reminder: society meeting on Sunday at 6 pm in the hall.",
    "Your order has been delivered. Thank you for shopping with us.", "Sharma ji, kitaab mil gayi, dhanyavaad",
]


def screen(message, sender):
    labels = ["Navigate up", sender, "Call", "More options", f"Texting with {sender} (SMS/MMS)", "Unread", message, "10:11 PM", "Text message"]
    return [{"id": n, "label": label, "type": "text", "clickable": False, "checked": None} for n, label in enumerate(labels, 1)]


async def main():
    async def silent(*_):
        return ""

    sarvam.speak = sarvam.write = silent  # only the verdict matters here
    async def verdict(message, sender):
        items = app.safety.clean_items([{**i, "password": False} for i in screen(message, sender)])
        return (await app.check_message(app.Session(), items))["verdict"]

    scams = await asyncio.gather(*[verdict(m, "(900) 000-0000") for m in SCAMS])
    normal = await asyncio.gather(*[verdict(m, "(900) 000-0000" if i > 5 else "Rahul") for i, m in enumerate(NORMAL)])
    for m, v in zip(SCAMS + NORMAL, scams + normal):
        print(f"{v:17} {m[:80]}")
    print(f"Scams: {scams.count('likely_scam')}/{len(SCAMS)} flagged, {scams.count('no_warning_signs')} missed")
    print(f"Normal: {normal.count('no_warning_signs')}/{len(NORMAL)} fine, {normal.count('likely_scam')} wrongly called scams")


if __name__ == "__main__":
    asyncio.run(main())
