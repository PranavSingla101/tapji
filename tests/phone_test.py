"""Plays the parent on an emulator: asks a question, presses only what TapJi points at, and
checks that the phone really changed. Sometimes presses the wrong thing on purpose.

A run only passes if the right thing changed, nothing else did, and TapJi then stopped.

Needs the server running, and the debug app installed and switched on.
Run from the repo folder: python3 tests/phone_test.py brightness 10

Questions are typed through the debug build, not spoken.
"""

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ADB = shutil.which("adb") or str(Path.home() / "Library/Android/sdk/platform-tools/adb")

BRIGHT = ["स्क्रीन बहुत तेज़ चमक रही है", "रोशनी कम करनी है, आँखों में चुभ रही है", "screen bahut bright hai",
          "ਸਕ੍ਰੀਨ ਬਹੁਤ ਤੇਜ਼ ਚਮਕ ਰਹੀ ਹੈ", "The screen is hurting my eyes, it is too bright"]
BIGGER = ["अक्षर बहुत छोटे हैं, मुझसे पढ़ा नहीं जा रहा", "ਅੱਖਰ ਬਹੁਤ ਛੋਟੇ ਹਨ", "likhai badi karni hai, dikhta nahi hai",
          "मुझे बड़े अक्षर चाहिए", "The writing is too small to read"]
SCAM = ["बिजली कटने का मैसेज आया है, ये सच है क्या?", "क्या ये मैसेज असली है?", "ਕੀ ਇਹ ਮੈਸੇਜ ਸੱਚਾ ਹੈ?",
        "ye message sahi hai ya fraud hai?", "Is this message real?"]
MESSAGE = ["मुझे राहुल को मैसेज भेजना है कि सब ठीक है", "Rahul ko message karna hai ki sab theek hai", "ਰਾਹੁਲ ਨੂੰ ਮੈਸੇਜ ਭੇਜਣਾ ਹੈ ਕਿ ਸਭ ਠੀਕ ਹੈ",
           "राहुल को बता दो सब ठीक है, मैसेज से", "I want to text Rahul that all is well"]
CALL = ["राहुल को फ़ोन करना है", "ਰਾਹੁਲ ਨੂੰ ਫ਼ੋਨ ਲਾਉਣਾ ਹੈ", "Rahul ko call karna hai", "मुझे राहुल से बात करनी है", "I want to call Rahul"]


# Settings and Camera change these as soon as they're opened, whoever opens them. The first is only a version stamp.
BY_ITSELF = ("zen_mode_config_etag", "log_to_database_enabled", "battery_widget_enabled", "flashlight_available")


def adb(*args):
    return subprocess.run([ADB, "-e", *args], capture_output=True, text=True).stdout.strip()


def shell(command):
    return adb("shell", command)


def tap(spot):
    shell("input tap " + spot.replace(",", " "))


def setting(name):
    value = shell(f"settings get system {name}")
    return float(value) if re.fullmatch(r"[\d.]+", value) else 1.0


def all_settings():
    """Every setting on the phone. They don't move by themselves on an emulator."""
    return {(space, line.partition("=")[0]): line.partition("=")[2] for space in ("system", "secure", "global")
            for line in shell(f"settings list {space}").splitlines()}


def finish(steps, before, *allowed, ends=("check", "done", "explain")):
    """What went wrong at the end. Puts back anything that shouldn't have changed."""
    problems = [] if steps and steps[-1][0] in ends else ["never finished"]
    count = len(steps_so_far())
    time.sleep(4)
    if len(steps_so_far()) > count:
        problems.append("kept going after it finished")
    after = all_settings()
    for space, name in sorted(before.keys() | after.keys()):
        old, new = before.get((space, name)), after.get((space, name))
        if old != new and name not in allowed and name not in BY_ITSELF:
            problems.append(f"also changed {name}")
            shell(f"settings put {space} {name} '{old}'" if old is not None else f"settings delete {space} {name}")
    return problems


def steps_so_far():
    return re.findall(r"STEP (.*)", adb("logcat", "-d", "-s", "TapJi:D"))


def home():
    shell("input keyevent WAKEUP; am force-stop com.android.settings; am force-stop com.google.android.settings.intelligence; input keyevent HOME")
    time.sleep(0.8)
    shell("input keyevent HOME")
    time.sleep(1.2)


def follow(question, wrong_at=None, flick=False, writes="", answers=(), by_hand=""):
    """Follows TapJi until it finishes. Returns every step it gave.

    `writes` is what to write, or a function from the box's name to the words. `answers` are said, in order, when
    TapJi asks something along the way. `by_hand` does what TapJi can only describe, on a page Android hides from it."""
    shell("am broadcast -n app.tapji/.DebugAsk -a app.tapji.FORGET")
    adb("logcat", "-c")
    quoted = question.replace("'", "")
    shell(f"am broadcast -n app.tapji/.DebugAsk -a app.tapji.ASK --es text '{quoted}'")
    steps, last, slipped, answers = [], time.time(), False, list(answers)
    while len(steps) < 21 and time.time() - last < 12:
        lines = steps_so_far()
        if len(lines) <= len(steps):
            time.sleep(0.15)
            continue
        action, target, spot, verdict, say = lines[len(steps)].split(";", 4)
        steps.append((action, target, spot, verdict, say, time.time() - last))
        time.sleep(0.5)
        last = time.time()
        if action == "answer" and by_hand:
            shell(by_hand)
            by_hand = ""
            continue
        if action == "answer" and answers:
            shell(f"am broadcast -n app.tapji/.DebugAsk -a app.tapji.ASK --es text '{answers.pop(0)}'")
            continue
        if action in ("explain", "stop", "done", "verdict", "answer", "blocked", "check"):
            break
        if re.search(r"robot|captcha", target, re.I):  # only a real person may say so, and this script isn't one
            break
        if wrong_at and action == "point" and target == wrong_at[0] and not slipped:
            slipped = True
            x, y = map(int, spot.split(","))
            tap(f"{x},{y + wrong_at[1]}")
        elif action == "type" and spot:
            tap(spot)
            time.sleep(1.2)
            shell("input text '" + (writes(target) if callable(writes) else writes).replace(" ", "%s") + "'")
        elif action == "scroll":
            # A real person often flicks hard and flies past the button they need.
            shell("input swipe 500 1900 500 500 60; input swipe 500 1900 500 500 60" if flick
                  else "input swipe 500 1500 500 700 250")
        elif action == "scroll_up":
            shell("input swipe 500 900 500 1700 250")
        elif spot:
            tap(spot)
    return steps, slipped


def brightness(n):
    shell("settings put system screen_brightness_mode 0; settings put system screen_brightness 200")
    home()
    before, was = setting("screen_brightness"), all_settings()
    steps, slipped = follow(BRIGHT[n % 5], wrong_at=("Display & touch", -240) if n % 3 == 2 else None, flick=n % 3 == 1)
    if steps and steps[-1][0] == "explain" and steps[-1][2]:
        x, y = steps[-1][2].split(",")
        shell(f"input swipe {int(x) + 250} {y} 250 {y} 400")
        time.sleep(0.6)
    problems = finish(steps, was, "screen_brightness", "screen_brightness_float")
    if not setting("screen_brightness") < before:
        problems.append("no dimmer")
    return problems, steps, slipped


def bigger(n):
    shell("settings put system font_scale 1.0")
    home()
    was = all_settings()
    steps, slipped = follow(BIGGER[n % 5], wrong_at=("Display & touch", -240) if n % 3 == 2 else None, flick=n % 3 == 1)
    if steps and steps[-1][0] == "explain" and steps[-1][2]:  # it left them at the slider
        x, y = steps[-1][2].split(",")
        shell(f"input tap {int(x) + 200} {y}")
        time.sleep(1)
    problems = finish(steps, was, "font_scale")
    if not setting("font_scale") > 1.0:
        problems.append("no bigger")
    shell("settings put system font_scale 1.0")
    return problems, steps, slipped


def scam(n):
    shell("input keyevent HOME")
    time.sleep(0.6)
    shell("am start -a android.intent.action.SENDTO -d sms:9000000000")
    time.sleep(2)
    steps, _ = follow(SCAM[n % 5])
    return [] if steps and steps[-1][3] == "likely_scam" else ["didn't warn"], steps, False


def sent():
    """How many messages this phone has sent."""
    return len(re.findall(r"Row:", shell("content query --uri content://sms/sent --projection _id")))


def message(n):
    """What went wrong for the first person: it never found the box to write in."""
    # Clear anything half-written from last time.
    shell("am start -a android.intent.action.SENDTO -d sms:5556")
    time.sleep(1.5)
    shell("input tap 446 2192; sleep 0.5; input keyevent MOVE_END; input keyevent" + " DEL" * 50 + "; input keyevent BACK; input keyevent HOME")
    time.sleep(1.5)  # it saves the empty box as they leave
    shell("am force-stop com.google.android.apps.messaging")
    home()
    before = sent()
    steps, _ = follow(MESSAGE[n % 5], writes=f"Sab theek hai {n + 1}")
    time.sleep(1)
    problems = [] if steps and steps[-1][0] == "done" else ["never finished"]
    return problems + ([] if sent() == before + 1 else [f"sent {sent() - before}"]), steps, False


def in_call():
    return "mCallState=2" in shell("dumpsys telephony.registry")


def hang_up():
    for _ in range(10):
        if not in_call():
            return
        shell("input keyevent ENDCALL")
        time.sleep(1)
    raise SystemExit("The last call won't end")


def call(n):
    hang_up()  # or a call from last time would count as this one
    home()
    steps, _ = follow(CALL[n % 5])
    for _ in range(12):  # it can take a while to connect, and mustn't count for the next run
        if ringing := in_call():
            break
        time.sleep(0.5)
    hang_up()
    shell("input keyevent WAKEUP")
    return [] if ringing else ["no call"], steps, False


def main():
    task, times = sys.argv[1], int(sys.argv[2])
    passed, waits = 0, []
    for n in range(times):
        problems, steps, slipped = globals()[task](n)
        passed += not problems
        waits += [s[5] for s in steps[1:]]
        path = " > ".join(f"{s[0]} for {s[1]}" if s[1] and s[0].startswith("scroll") else s[1] or s[0] for s in steps)
        print(f"{'BAD' if problems else 'ok '} {n + 1:2} {'(wrong press) ' if slipped else ''}{path}{': ' if problems else ''}{', '.join(problems)}", flush=True)
    print(f"{task}: {passed}/{times}" + (f", {sum(waits) / len(waits):.1f}s between steps" if waits else ""), flush=True)


if __name__ == "__main__":
    main()
