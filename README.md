# TapJi

**It shows. You tap.**

TapJi helps parents find their way around an Android phone in their own language. They say what's wrong, and a finger on the screen shows them what to press, one step at a time.

![TapJi pointing at Brightness level, recovering from a wrong press, and warning about a scam message](docs/on-phone.png)

> **Status: early, and working on a virtual phone.** The app and server run together on an Android 15 emulator. It hasn't been tried on a real phone or with a real parent. Built for the Sarvam Year-End Hackathon.

> **Being rebuilt, 26 December 2026.** The [first design](docs/archive/first-design.md) couldn't handle surprises, so TapJi now has a proper brain. The results below that are marked "first design" haven't been repeated yet.

## The problem

"Beta, the screen is too bright." "How do I send this photo?" "Is this message real?"

Most families have one person who answers these questions, usually over the phone and without being able to see the screen. When that person is busy, the parent is stuck.

## How it works

1. Tap the round button. It floats over other apps.
2. Say the problem in your own words. You don't need to know what the setting is called.
3. A finger points at what to press, and a voice says it: "Display dabaiye."
4. Press it. The finger moves to the next step.
5. On the last screen, TapJi explains the control. If a press changed the setting, it stops pointing and asks: "Is it okay now?"

**Pressed the wrong thing?** It says "no problem" and carries on from there.
**Want to know why?** Ask, and it explains that step.
**Scrolled past it?** It remembers what went by, and tells you which way to slide.
**Sorted?** Say "it's done" or "thank you", and it stops. It asks rather than claiming a job is done, unless it saw proof, such as a message being sent.
**Stuck?** It thinks for longer, then tries another way from the home screen. If that fails too, it says so, and suggests asking someone at home.

There's a clickable sketch in [screens.html](screens.html). Download it and open it in a browser.

## What works so far

| Part | Status |
|---|---|
| Server | Works. On screens saved from the emulator, it chose the right next step in 36 of 37 cases and followed a conversation in 28 of 28 |
| Android app | First version works: floating button, pointing finger, voice |

On a virtual Pixel 8 with Android 15, a test script plays the parent: it asks in different words, presses only what TapJi points at, sometimes presses the wrong thing, and checks that the phone really changed. For brightness and text size, it also checks that nothing else changed and that TapJi stopped. Those questions are typed, not spoken. One person has also spoken to it in Hindi, and it understood every word.

| Task | Result |
|---|---|
| Send someone a message | 3 of 3 |
| Change the brightness | 3 of 3, including one wrong press |
| Make the text bigger | 3 of 3, including one wrong press |
| Call someone | 3 of 3 |
| Find the app that sends money | Built, not tried with a payment app installed |
| Check whether a message looks like a scam | 3 of 3, always the same message. In a separate test of 20 made-up messages, it flagged all 10 scams and none of the normal ones |
| Send a photo on WhatsApp | Not started |

**Tasks it was never built for.** We wrote 17 of these to see how it copes with surprises, such as setting an alarm, saving a contact, dialling a number or turning off the location. The first version got 6 of the first ten. We fixed the general faults they showed, never one task at a time, and then ran them all again: it now gets 16 of the 17. Known gaps:

- Entering a time or a number sometimes takes a detour, such as rubbing out a digit and typing it again. Those steps can take 5 to 7 seconds.
- Once, partway through setting a timer, it went quiet. It hasn't happened again in five more tries, and we don't know why it did.
- With a message written but not sent, it sometimes asks "is it sorted?" instead of pointing at Send. On one saved screen that happened 2 times in 20. It hasn't happened on the virtual phone.
- Android hides some pages from apps like this one, such as Wi-Fi. There TapJi can only explain in words.
- The one it doesn't get, stopping the screen from turning, can't be done on the virtual phone.

## Built on Sarvam

| Model | What it does in TapJi |
|---|---|
| **Saaras v4** | Hears the problem and recognises the language |
| **Token Factory** | Runs the brain. DeepSeek V4.1 Flash, hosted by Sarvam, looks at the goal, the conversation and the screen, then decides the next step. Gemma 4 takes over if it's down |
| **Sarvam Prism** | Judges suspicious messages, and gives a second opinion before TapJi points at something like Delete or Buy. If it isn't certain, TapJi asks the person first |
| **Sarvam 105B** | Gives the reason a message looks like a scam, in their language. The verdict and the advice are fixed lines |
| **Sarvam Translate** | Translates the backup lines used when the brain's own words aren't fit to speak. Hindi, Punjabi and English are written by hand |
| **Bulbul v4 Flash** | Speaks each step in their language |

It can reply in 10 Indian languages, plus English: Hindi, Punjabi, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Tamil and Telugu. Native speakers haven't checked the wording yet.

## What it won't do

- **It never presses anything for you.** It has no code for tapping or typing.
- **It never helps inside payment or bank apps.** It shows you which app sends money, then hides and stops reading the screen. It knows the common ones by name, and asks Android which other apps take UPI payments. We checked that with a pretend payment app, not a real one. WhatsApp can take payments too, so there it stops at any page that asks for a UPI PIN.
- **It never tells you a message is safe.** It points out warning signs, or says it can't see any. Those lines are fixed, and code checks everything else it says.
- **It never plays down a risky button.** Before Delete, Buy or Reset, it asks if that's what you want, unless you've clearly said so. This check isn't perfect: in 40 made-up examples it got 37 right.

## Your privacy

While it's helping, TapJi sends these to Sarvam, through a small server:

- your recorded question
- the words on the screen, which can include an open chat or a message you're writing
- which buttons you pressed
- the names of the apps on the phone (leaving out bank apps), and a few settings such as brightness and Wi-Fi

**Pictures never leave the phone.** Some apps don't tell Android about everything on the screen. So during a task, TapJi also looks at a picture of the screen. The phone reads the words in it and throws the picture away. It's never saved or sent. TapJi takes no pictures in bank or payment apps, or on a page with a password box.

It never sends password fields or anything from payment apps, and it blanks out short codes such as OTPs first, even with gaps in them, along with card and Aadhaar numbers. Ten-digit phone numbers written without gaps are left in, because dialling and saving contacts need them.

## Set it up

You need Python 3.10 or newer, a [Sarvam API key](https://indus.sarvam.ai/key-management), and Android Studio with an emulator running Android 11 or newer.

### 1. The server

```bash
git clone https://github.com/PranavSingla101/tapji.git
cd tapji
python3 -m venv server/.venv
server/.venv/bin/pip install -r server/requirements.txt
cp server/.env.example server/.env
```

Put your key in `server/.env`, then:

```bash
# Check TapJi's own rules. Needs no key
server/.venv/bin/python -m pytest tests

# Make one real call to each model
server/.venv/bin/python tests/try_live.py

# See how often it thinks of the right next step
server/.venv/bin/python tests/brain_test.py steps

# See if it follows a conversation. Wait a minute first: Sarvam allows 50 questions a minute
server/.venv/bin/python tests/brain_test.py talk

# See how well it spots scams
server/.venv/bin/python tests/message_test.py

# Try one step in all 11 languages
server/.venv/bin/python tests/try_languages.py

# Start the server
cd server && .venv/bin/uvicorn app:app --port 8000
```

With the server running, ask it something without a phone:

```bash
curl localhost:8000/ask -F session=test -F language=hi-IN -F "text=स्क्रीन बहुत तेज़ चमक रही है" \
  -F 'screen={"package":"com.android.settings","items":[{"id":1,"label":"Battery","clickable":true},{"id":2,"label":"Display","clickable":true}]}'
```

It should reply with `"action": "point"` and the label `Display`.

### 2. The app

Keep the server running and start an emulator. Open the `android` folder in Android Studio and press Run, or use the command line:

```bash
cd android && ./gradlew installDebug
```

The command line needs Java 17 or newer, and `ANDROID_HOME` set to your Android SDK folder.

Then, on the phone:

1. Open TapJi and turn on the microphone.
2. Turn on "Reading the screen": find TapJi in the list and switch it on. Android shows a warning first.
3. Go to any screen, tap the round button and say what you need.

To speak to the emulator, open its Extended controls, choose Microphone, and turn on the host microphone. To test without speaking:

```bash
adb shell "am broadcast -n app.tapji/.DebugAsk -a app.tapji.ASK --es text 'the screen is too bright'"
```

To run the tasks it was never built for, use `python3 tests/new_tasks.py run`. To run the same test as the table above, with the server running and the app switched on (`message`, `brightness`, `bigger`, `scam` or `call`, and how many times):

```bash
python3 tests/phone_test.py brightness 3
```

`scam` needs a test message from 9000000000 in the Messages app, and `call` and `message` need a contact named Rahul.

For a real phone connected by USB, run `adb reverse tcp:8000 tcp:8000`, then install with `./gradlew installDebug -PtapjiServer=http://localhost:8000`. This hasn't been tried yet.

## More

- [IDEA.md](IDEA.md): what it does and the decisions behind it
- [BUILD-PLAN.md](BUILD-PLAN.md): how it's being built
