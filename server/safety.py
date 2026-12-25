"""Rules in plain code. No model can override these."""

import re

# Nothing on screen in these apps is ever read by a model.
BLOCKED_APPS = {
    "net.one97.paytm", "com.phonepe.app", "com.google.android.apps.nbu.paisa.user",
    "in.org.npci.upiapp", "in.amazon.mShop.android.shopping", "com.sbi.lotusintouch",
    "com.csam.icici.bank.imobile", "com.snapwork.hdfc", "com.axis.mobile",
    "com.dreamplug.androidapp", "com.mobikwik_new",
}
BLOCKED_WORDS = re.compile(r"bank|upi|wallet|paisa", re.I)
MONEY_APPS = ("paytm", "phonepe", "google pay", "gpay", "bhim")
CODE = re.compile(r"(?<!\d)\d{4,8}(?!\d)")


def is_blocked(package: str) -> bool:
    return package in BLOCKED_APPS or bool(BLOCKED_WORDS.search(package))


def clean_items(items: list[dict]) -> list[dict]:
    """Drop password fields and unlabelled items, and blank out codes such as OTPs."""
    return [
        {**item, "label": CODE.sub("####", item["label"])}
        for item in items
        if item["label"].strip() and not item["password"]
    ]


def find_target(items: list[dict], item_id, label) -> dict | None:
    """The item only if its number AND label match something they can use on screen now."""
    for item in items:
        if item["id"] == item_id and (item["clickable"] or item["type"] == "slider"):
            return item if item["label"].strip().lower() == str(label).strip().lower() else None
    return None


def find_money_app(items: list[dict]) -> dict | None:
    for name in MONEY_APPS:
        for item in items:
            if item["clickable"] and item["label"].strip().lower() == name:
                return item
    return None
