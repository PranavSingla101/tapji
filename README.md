# TapJi

**It shows. You tap.**

TapJi helps parents find their way around an Android phone in their own language. They say what's wrong, and a finger on the screen shows them what to press, one step at a time.

![TapJi pointing at Brightness level, recovering from a wrong press, and warning about a scam message](docs/on-phone.png)

> **Status: early, and working on a virtual phone.** The app and server run together on an Android 15 emulator. It hasn't been tried on a real phone or with a real parent. Built for the Sarvam Year-End Hackathon.

## The problem

"Beta, the screen is too bright." "How do I send this photo?" "Is this message real?"

Most families have one person who answers these questions, usually over the phone and without being able to see the screen. When that person is busy, the parent is stuck.

## How it works

1. Tap the round button. It floats over other apps.
2. Say the problem in your own words. You don't need to know what the setting is called.
3. A finger points at what to press, and a voice says it: "Display dabaiye."
4. Press it. The finger moves to the next step.
5. On the last screen, TapJi explains what the control does.

**Pressed the wrong thing?** It says "no problem" and carries on from there.
**Want to know why?** Ask, and it explains that step.
**Scrolled past it?** It remembers what went by, and tells you which way to slide.
**Sorted?** Say "it's done" or "thank you", and it stops.

There's a clickable sketch in [screens.html](screens.html). Download it and open it in a browser.

## What works so far

| Part | Status |
|---|---|
| Server | Works. Chooses the right next step in 26 of 28 cases, on eleven screens from the emulator |
| Android app | First version works: floating button, pointing finger, voice |

On a virtual Pixel 8 with Android 15, a test script plays the parent: it asks in different words, presses only what TapJi points at, sometimes presses the wrong thing, and checks that the phone really changed. Those questions are typed, not spoken. One person has also spoken to it in Hindi, and it understood every word.

| Task | Result |
|---|---|
| Change the brightness | 3 of 3, including one wrong press |
| Make the text bigger | 3 of 3, including one wrong press |
| Call someone | 3 of 3 |
| Find the app that sends money | Built, not tried with a payment app installed |
| Check whether a message looks like a scam | 3 of 3. In a separate test of 20 made-up messages, it flagged all 10 scams and none of the normal ones |
| Send a photo on WhatsApp | Not started |

## Built on Sarvam

| Model | What it does in TapJi |
|---|---|
| **Saaras v4** | Hears the problem and recognises the language |
| **Sarvam Prism** | Works out what kind of help they want, picks the next button from what's on screen, and judges suspicious messages |
| **Sarvam 105B** | Explains things in their language: why a step matters, how to use the last control, and what's wrong with a message |
| **Sarvam Translate** | Puts the short steps into the other eight languages. Hindi, Punjabi and English are written by hand |
| **Bulbul v4 Flash** | Speaks each step in their language |

It can reply in 10 Indian languages, plus English: Hindi, Punjabi, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Tamil and Telugu. Native speakers haven't checked the wording yet.

## What it won't do

- **It never presses anything for you.** It has no code for tapping or typing.
- **It never helps inside payment or bank apps.** It shows you which app sends money, then hides and stops reading the screen.
- **It never tells you a message is safe.** It points out warning signs, or says it can't see any.

## Your privacy

While it's helping, TapJi sends your recorded question and the text on the screen to Sarvam, through a small server. That can include what's in an open chat. It doesn't send screenshots, password fields, or anything from payment apps, and it blanks out short codes such as OTPs first.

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

# Make one real call to each Sarvam model
server/.venv/bin/python tests/try_live.py

# See how often it picks the right button
server/.venv/bin/python tests/button_test.py

# See if it follows a conversation
server/.venv/bin/python tests/talk_test.py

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

To run the same test as the table above, with the server running and the app switched on (`brightness`, `bigger`, `scam` or `call`, and how many times):

```bash
python3 tests/phone_test.py brightness 3
```

`scam` needs a test message from 9000000000 in the Messages app, and `call` needs a contact named Rahul.

For a real phone connected by USB, run `adb reverse tcp:8000 tcp:8000`, then install with `./gradlew installDebug -PtapjiServer=http://localhost:8000`. This hasn't been tried yet.

## More

- [IDEA.md](IDEA.md): what it does and the decisions behind it
- [BUILD-PLAN.md](BUILD-PLAN.md): how it's being built
