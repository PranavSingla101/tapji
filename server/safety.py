"""Rules in plain code. No model can override these."""

import re

# Nothing on screen in these apps is ever read by a model.
BLOCKED_APPS = {
    "net.one97.paytm", "com.phonepe.app", "com.google.android.apps.nbu.paisa.user",
    "in.org.npci.upiapp", "in.amazon.mShop.android.shopping", "com.sbi.lotusintouch",
    "com.csam.icici.bank.imobile", "com.snapwork.hdfc", "com.axis.mobile",
    "com.dreamplug.androidapp", "com.mobikwik_new", "com.Version1",  # the last is PNB ONE
}
BLOCKED_WORDS = re.compile(r"bank|upi|wallet|paisa", re.I)
# Keep in step with PAYMENT in the app's Phone.kt.
MONEY_APPS = ("paytm", "phonepe", "google pay", "gpay", "bhim")
CODE = re.compile(r"(?<!\d)\d{4,8}(?!\d)")
# A code with gaps, such as 482 913. Tried second: on its own it would let parts of a phone number through.
SPACED = re.compile(r"(?<![\d#])(?<![\d#][ \u00a0\u2009.-])\d{1,4}(?:[ \u00a0\u2009.-]\d{1,4})+(?![ \u00a0\u2009.-]?[\d#])")
LONG = re.compile(r"(?<![\d+])\d{12,19}(?!\d)")  # cards and Aadhaar. A phone number with its country code starts with +


def is_blocked(package: str) -> bool:
    return package in BLOCKED_APPS or bool(BLOCKED_WORDS.search(package))


def hide_codes(text: str) -> str:
    """Keep in step with hideCodes in the app's ScreenReader.kt."""
    text = LONG.sub("####", CODE.sub("####", text))
    return SPACED.sub(lambda m: "####" if 4 <= sum(c.isdigit() for c in m[0]) <= 8 else m[0], text)


def clean_items(items: list[dict]) -> list[dict]:
    """Drop password fields and unlabelled items, and blank out codes such as OTPs."""
    return [
        {**item, "label": hide_codes(item["label"])}
        for item in items
        if item["label"].strip() and not item["password"]
    ]
