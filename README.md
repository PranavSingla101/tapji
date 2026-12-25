# TapJi

**It shows. You tap.**

TapJi helps parents find their way around an Android phone in their own language. They say what's wrong, and a finger on the screen shows them what to press, one step at a time.

> **Status: early.** The server works with the real Sarvam models on screens saved from a virtual phone. There's no Android app yet, so nothing runs on a phone. This README describes what's being built for the Sarvam Year-End Hackathon.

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

There's a clickable sketch in [screens.html](screens.html). Download it and open it in a browser.

## What works so far

| Part | Status |
|---|---|
| Server | Works. Chooses the right next step in 21 of 23 cases, on nine screens saved from a virtual Pixel 8 |
| Android app | Not started |

None of these work on a phone yet:

| Task | Status |
|---|---|
| Change the brightness | Not started |
| Call someone | Not started |
| Find the app that sends money | Not started |
| Check whether a message looks like a scam | Not started |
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

This sets up the server. The Android app will be added here when it exists.

You need Python 3.10 or newer and a [Sarvam API key](https://indus.sarvam.ai/key-management).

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

## More

- [IDEA.md](IDEA.md): what it does and the decisions behind it
- [BUILD-PLAN.md](BUILD-PLAN.md): how it's being built
