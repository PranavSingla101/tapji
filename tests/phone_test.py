"""Plays the parent on an emulator: asks a question, presses only what TapJi points at, and
checks that the phone really changed. Sometimes presses the wrong thing on purpose.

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


def adb(*args):
    return subprocess.run([ADB, "-e", *args], capture_output=True, text=True).stdout.strip()


def shell(command):
    return adb("shell", command)


def tap(spot):
    shell("input tap " + spot.replace(",", " "))


def setting(name):
    value = shell(f"settings get system {name}")
    return float(value) if re.fullmatch(r"[\d.]+", value) else 1.0


def home():
    shell("input keyevent WAKEUP; am force-stop com.android.settings; input keyevent HOME")
    time.sleep(0.8)
    shell("input keyevent HOME")
    time.sleep(1.2)


def follow(question, wrong_at=None, stop=lambda step: False, flick=False, writes=""):
    """Follows TapJi until it finishes. Returns every step it gave."""
    shell("am broadcast -n app.tapji/.DebugAsk -a app.tapji.FORGET")
    adb("logcat", "-c")
    quoted = question.replace("'", "")
    shell(f"am broadcast -n app.tapji/.DebugAsk -a app.tapji.ASK --es text '{quoted}'")
    steps, last, slipped = [], time.time(), False
    while len(steps) < 21 and time.time() - last < 12:
        lines = re.findall(r"STEP (.*)", adb("logcat", "-d", "-s", "TapJi:D"))
        if len(lines) <= len(steps):
            time.sleep(0.15)
            continue
        action, target, spot, verdict, say = lines[len(steps)].split(";", 4)
        steps.append((action, target, spot, verdict, say, time.time() - last))
        time.sleep(0.5)
        last = time.time()
        if action in ("explain", "stop", "done", "verdict", "answer", "blocked") or stop(steps[-1]):
            break
        if wrong_at and action == "point" and target == wrong_at[0] and not slipped:
            slipped = True
            x, y = map(int, spot.split(","))
            tap(f"{x},{y + wrong_at[1]}")
        elif action == "type" and spot:
            tap(spot)
            time.sleep(1.2)
            shell("input text '" + writes.replace(" ", "%s") + "'")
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
    before = setting("screen_brightness")
    steps, slipped = follow(BRIGHT[n % 5], wrong_at=("Display & touch", -240) if n % 3 == 2 else None, flick=n % 3 == 1)
    if steps and steps[-1][0] == "explain" and steps[-1][2]:
        x, y = steps[-1][2].split(",")
        shell(f"input swipe {int(x) + 250} {y} 250 {y} 400")
        time.sleep(0.6)
    return setting("screen_brightness") < before, steps, slipped


def bigger(n):
    shell("settings put system font_scale 1.0")
    home()
    steps, slipped = follow(BIGGER[n % 5], wrong_at=("Display & touch", -240) if n % 3 == 2 else None, flick=n % 3 == 1,
                            stop=lambda s: s[1] == "Make larger")
    if steps and steps[-1][2]:
        x, y = steps[-1][2].split(",")
        shell(f"input tap {x} {y}" if steps[-1][1] == "Make larger" else f"input tap {int(x) + 200} {y}")
        time.sleep(1)
    grew = setting("font_scale") > 1.0
    shell("settings put system font_scale 1.0")
    return grew, steps, slipped


def scam(n):
    shell("input keyevent HOME")
    time.sleep(0.6)
    shell("am start -a android.intent.action.SENDTO -d sms:9000000000")
    time.sleep(2)
    steps, _ = follow(SCAM[n % 5])
    return bool(steps) and steps[-1][3] == "likely_scam", steps, False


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
    return sent() == before + 1 and steps[-1][0] == "done", steps, False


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
    time.sleep(1)
    ringing = in_call()
    hang_up()
    shell("input keyevent WAKEUP")
    return ringing, steps, False


def main():
    task, times = sys.argv[1], int(sys.argv[2])
    passed, waits = 0, []
    for n in range(times):
        ok, steps, slipped = globals()[task](n)
        passed += ok
        waits += [s[5] for s in steps[1:]]
        path = " > ".join(f"{s[0]} for {s[1]}" if s[1] and s[0].startswith("scroll") else s[1] or s[0] for s in steps)
        print(f"{'ok ' if ok else 'BAD'} {n + 1:2} {'(wrong press) ' if slipped else ''}{path}", flush=True)
    print(f"{task}: {passed}/{times}" + (f", {sum(waits) / len(waits):.1f}s between steps" if waits else ""), flush=True)


if __name__ == "__main__":
    main()
