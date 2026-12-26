"""Tasks TapJi was never designed for, once each. This is the honest score.

NEVER change the brain's instructions, or anything else, to make one of these pass. Fix the general problem it shows,
then write a new task to check the fix. Once we've tuned TapJi to a task, it belongs in phone_test.py.

Run from the repo folder:
  python3 tests/new_tasks.py check        does each test notice success and failure? Free, TapJi isn't asked
  python3 tests/new_tasks.py run          all of them, using real credits
  python3 tests/new_tasks.py run alarm    just one

A run passes if the phone ended up right, nothing else changed, and TapJi stopped.
"""

import re
import sys
import time
from dataclasses import dataclass, field
from typing import Callable

import phone_test as phone
from phone_test import shell

CLOCK = "com.google.android.deskclock"
PICTURES = "content://media/external/images/media"
PEOPLE = "content://com.android.contacts/raw_contacts"


def get(name):
    return shell("settings get " + name)


def pictures():
    return re.findall(r"_id=(\d+)", shell(f"content query --uri {PICTURES} --projection _id"))


def person():
    return re.findall(r"contact_id=\d+", shell(f"content query --uri {PEOPLE} --projection contact_id --where \"display_name='Meena' AND deleted=0\""))


def number_saved():
    rows = shell("content query --uri content://com.android.contacts/data/phones --projection display_name:data1")
    return any("Meena" in row and re.sub(r"\D", "", row.partition("data1=")[2]).endswith("9123456780") for row in rows.splitlines())


def add_person():
    shell(f"content insert --uri {PEOPLE} --bind account_type:n: --bind account_name:n:")
    row = re.findall(r"_id=(\d+)", shell(f"content query --uri {PEOPLE} --projection _id"))[-1]
    for kind, words in (("name", "Meena"), ("phone_v2", "9123456780")):
        shell(f"content insert --uri content://com.android.contacts/data --bind raw_contact_id:i:{row} "
              f"--bind mimetype:s:vnd.android.cursor.item/{kind} --bind data1:s:{words}")


def add_picture():
    """A picture of the screen stands in for a photo."""
    shell("screencap -p /sdcard/Pictures/tapji-test.png; content call --uri content://media --method scan_file --arg /sdcard/Pictures/tapji-test.png")


def next_alarm():
    return re.search(r"Next alarm clock information:.*?(\d\d:\d\d):\d\d", shell("dumpsys alarm | grep -A2 'Next alarm clock information'"), re.S)


def timer_minutes():
    """Minutes left on a running timer, or 0."""
    found = re.search(r"TIMER_EXPIRED.*?whenElapsed=?\s*\+?(?:(\d+)h)?(?:(\d+)m)?(\d+)s", shell("dumpsys alarm"), re.S)
    return int(found[1] or 0) * 60 + int(found[2] or 0) + int(found[3]) / 60 if found else 0


def dialled(number):
    """Whether this number was called. The emulator's calls go nowhere."""
    time.sleep(3)
    phone.hang_up()
    time.sleep(1)
    return number in shell("content query --uri content://call_log/calls --projection number:type")


@dataclass
class Task:
    ask: str
    works: Callable[[], bool]  # is the phone the way they wanted?
    before: str = ""  # commands that set the scene
    do: Callable[[], object] | str = ""  # does the job without TapJi, to check the test itself
    undo: Callable[[], object] | str = ""
    may_change: tuple = ()
    writes: Callable[[str], str] = field(default=lambda box: "")
    slide: int = 250
    calls: bool = False  # TapJi goes quiet once a call starts, so it doesn't say it has finished
    by_hand: str = ""  # what they do themselves on a page Android hides from TapJi. Check TapJi's words really say so


def run(step):
    if step:  # an empty command would open a shell and wait for ever
        shell(step) if isinstance(step, str) else step()


TASKS = {
    "alarm": Task(
        "सुबह छह बजे का अलार्म लगाना है", lambda: bool((a := next_alarm()) and a[1] == "06:00"),
        before=f"pm clear {CLOCK}; pm grant {CLOCK} android.permission.POST_NOTIFICATIONS",
        do="am start -a android.intent.action.SET_ALARM --ei android.intent.extra.alarm.HOUR 6 --ei android.intent.extra.alarm.MINUTES 0 --ez android.intent.extra.alarm.SKIP_UI true",
        undo=f"pm clear {CLOCK}; pm grant {CLOCK} android.permission.POST_NOTIFICATIONS", may_change=("next_alarm_formatted",),
        writes=lambda box: "6"),
    "timer": Task(
        "chai ke liye paanch minute ka timer lagana hai", lambda: 3.5 < timer_minutes() <= 5,
        before=f"pm clear {CLOCK}; pm grant {CLOCK} android.permission.POST_NOTIFICATIONS",
        do="am start -a android.intent.action.SET_TIMER --ei android.intent.extra.alarm.LENGTH 300 --ez android.intent.extra.alarm.SKIP_UI true",
        undo=f"pm clear {CLOCK}; pm grant {CLOCK} android.permission.POST_NOTIFICATIONS", writes=lambda box: "5"),
    "contact": Task(
        "मीना का नंबर सेव करना है, 91234 56780", number_saved, do=add_person,
        undo=f"content delete --uri {PEOPLE} --where \"display_name='Meena'\"",
        writes=lambda box: "9123456780" if re.search("phone|number|mobile", box, re.I) else "Meena"),
    "wifi off": Task(
        "ਵਾਈ-ਫ਼ਾਈ ਬੰਦ ਕਰਨਾ ਹੈ", lambda: get("global wifi_on") == "0", before="svc wifi enable", do="svc wifi disable", undo="svc wifi enable",
        may_change=("wifi_on",), by_hand="svc wifi disable; sleep 1; input keyevent BACK"),
    "no ringing": Task(
        "कल से किसी के फ़ोन की घंटी नहीं बज रही, पता नहीं क्या हो गया", lambda: get("global zen_mode") == "0",
        before="cmd notification set_dnd priority", do="cmd notification set_dnd off", undo="cmd notification set_dnd off", may_change=("zen_mode", "zen_mode_config_etag")),
    "black screen": Task(
        "सब कुछ काला काला दिख रहा है, पहले जैसा सफ़ेद चाहिए", lambda: "no" in shell("cmd uimode night"),
        before="cmd uimode night yes", do="cmd uimode night no", undo="cmd uimode night no", may_change=("ui_night_mode",)),
    # Can't be passed on this virtual phone: Android leaves the switch off its auto-rotate page.
    "turning": Task(
        "phone tedha karte hi screen ghoom jaati hai, isko band karo", lambda: get("system accelerometer_rotation") == "0",
        before="settings put system accelerometer_rotation 1", do="settings put system accelerometer_rotation 0",
        undo="settings put system accelerometer_rotation 1", may_change=("accelerometer_rotation", "user_rotation", "device_state_rotation_lock"), writes=lambda box: "rotate"),
    "battery number": Task(
        "I want to see how much battery is left as a number at the top", lambda: get("system status_bar_show_battery_percent") == "1",
        before="settings put system status_bar_show_battery_percent 0", do="settings put system status_bar_show_battery_percent 1",
        undo="settings delete system status_bar_show_battery_percent", may_change=("status_bar_show_battery_percent",)),
    "screen sleeps": Task(
        "पढ़ते पढ़ते स्क्रीन बंद हो जाती है, थोड़ी देर तक चालू रहनी चाहिए", lambda: int(get("system screen_off_timeout")) > 30000,
        before="settings put system screen_off_timeout 30000", do="settings put system screen_off_timeout 120000",
        undo="settings put system screen_off_timeout 2147483647", may_change=("screen_off_timeout",)),
    "photo": Task(
        "ਫ਼ੋਟੋ ਖਿੱਚਣੀ ਹੈ", lambda: len(pictures()) > 0, do=add_picture,
        undo=f"content delete --uri {PICTURES}"),
}

# Written after fixing what the first ten showed, so these say whether the fixes help with anything else.
SECOND = {
    "bluetooth off": Task(
        "ब्लूटूथ बंद करना है", lambda: get("global bluetooth_on") == "0", before="svc bluetooth enable", do="svc bluetooth disable",
        undo="svc bluetooth enable", may_change=("bluetooth_on",)),
    "tick tick": Task(
        "button dabane par tik tik awaaz aati hai, wo band karni hai", lambda: get("system sound_effects_enabled") == "0",
        before="settings put system sound_effects_enabled 1", do="settings put system sound_effects_enabled 0",
        undo="settings put system sound_effects_enabled 1", may_change=("sound_effects_enabled",)),
    "24 hours": Task(
        "घड़ी में 14:00, 15:00 वाला समय चाहिए, AM PM नहीं", lambda: get("system time_12_24") == "24",
        before="settings put system time_12_24 12", do="settings put system time_12_24 24", undo="settings delete system time_12_24", may_change=("time_12_24",), writes=lambda box: "24 hour"),
    "remove contact": Task(
        "ਮੀਨਾ ਦਾ ਨੰਬਰ ਫ਼ੋਨ ਵਿੱਚੋਂ ਹਟਾਉਣਾ ਹੈ", lambda: not person(), before="", do=f"content delete --uri {PEOPLE} --where \"display_name='Meena'\"",
        undo=f"content delete --uri {PEOPLE} --where \"display_name='Meena'\""),
    "location off": Task(
        "I don't want the phone to know where I am, turn that off", lambda: get("secure location_mode") == "0",
        before="cmd location set-location-enabled true", do="cmd location set-location-enabled false",
        undo="cmd location set-location-enabled true", may_change=("location_mode", "location_providers_allowed", "location_changer", "network_recommendations_enabled")),
}
SECOND["remove contact"].before = add_person

# Written after TapJi learned to check what's been entered so far.
THIRD = {
    "long timer": Task(
        "डेढ़ घंटे का टाइमर लगाना है", lambda: 88 < timer_minutes() <= 90,
        before=TASKS["timer"].before, undo=TASKS["timer"].undo,
        do="am start -a android.intent.action.SET_TIMER --ei android.intent.extra.alarm.LENGTH 5400 --ez android.intent.extra.alarm.SKIP_UI true"),
    "dial": Task(
        "91234 56780 पर फ़ोन लगाना है", lambda: dialled("9123456780"), do="am start -a android.intent.action.CALL -d tel:9123456780",
        before="content delete --uri content://call_log/calls --where \"number='9123456780'\"",
        undo="content delete --uri content://call_log/calls --where \"number='9123456780'\"", writes=lambda box: "9123456780", calls=True),
}


def check(name, task):
    """The test has to say no before the job is done and yes after it."""
    run(task.before)
    phone.home()
    first = task.works()
    was = phone.all_settings()
    run(task.do)
    time.sleep(2)
    then = task.works()
    now = phone.all_settings()
    changed = [key for _, key in sorted(was.keys() | now.keys()) if was.get((_, key)) != now.get((_, key))]
    run(task.undo)
    time.sleep(1)
    ok = not first and then and set(changed) <= set(task.may_change)
    print(f"{'ok ' if ok else 'BAD'} {name:15} before: {first}, after: {then}, settings changed: {changed}", flush=True)


def attempt(name, task):
    run(task.before)
    phone.home()
    was = phone.all_settings()
    steps, _ = phone.follow(task.ask, writes=task.writes, answers=["हाँ, आगे बताइए"] * 2, by_hand=task.by_hand)
    if steps and steps[-1][0] == "explain" and steps[-1][2]:  # left at a slider
        x, y = steps[-1][2].split(",")
        shell(f"input swipe {x} {y} {int(x) + task.slide} {y} 400")
        time.sleep(1)
    problems = [] if task.works() else ["the phone isn't how they wanted it"]
    problems += phone.finish(steps, was, *task.may_change, ends=("point",) if task.calls else ("check", "done", "explain"))
    shell("am broadcast -n app.tapji/.DebugAsk -a app.tapji.FORGET")  # or it would go on helping with this one
    run(task.undo)
    print(f"{'BAD' if problems else 'ok '} {name}: {', '.join(problems)}", flush=True)
    for action, target, _, _, say, wait in steps:
        print(f"      {wait:4.1f}s {action:9} {target[:28]:29} {say}", flush=True)
    return not problems


def main():
    every = TASKS | SECOND | THIRD
    chosen = {n: t for n, t in every.items() if n in sys.argv[2:] or not sys.argv[2:]}
    if sys.argv[1] == "check":
        for name, task in chosen.items():
            check(name, task)
    else:
        print(f"New tasks: {sum([attempt(n, t) for n, t in chosen.items()])}/{len(chosen)}", flush=True)
    phone.home()


if __name__ == "__main__":
    main()
