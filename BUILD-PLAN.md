# TapJi build plan

Written 25 December 2026, before any code. See the [README](README.md) for what works now.

> **The design changed on 26 December.** One larger model now does the thinking, and plain code checks it. The [README](README.md) describes how it works now, and the [first design](docs/archive/first-design.md) explains why it changed.
>
> **Changed before that:** Prism picked the next button, not 105B. On 15 hand-typed screens, Prism got 14 right and 105B got 6 at best. 105B writes the explanations instead. Sarvam Translate now covers the eight languages without hand-written steps. [IDEA.md](IDEA.md) is the up-to-date description.

What the app does is in [IDEA.md](IDEA.md). How it looks is in [screens.html](screens.html).

*(inferred)* = my conclusion. *(untested)* = needs checking on the emulator.

**The deadline:** building ends at [12 AM IST on Dec 30](https://www.sarvam.ai/year-end-hackathon/faq), so Dec 29 is the last full day. All times are IST.

## 1. The loop

Almost everything is one loop:

```
Parent taps the mic and says the problem
        |
        v
   Read the screen <-----------------+
        |                            |
        v                            |
   Choose the ONE next button        |
        |                            |
        v                            |
   Finger points, voice says it      |
        |                            |
        v                            |
   Parent presses something ---------+
        |
        v
   Last screen: explain the control, finish
```

It chooses again after every press, using only the goal and the screen in front of it. That covers three of your decisions without extra code:

- **Starting midway:** if they're already in Settings, the first choice is Display.
- **A wrong press:** the next choice starts from wherever they landed, often "go back".
- **New problems:** nobody has to write a script for each task.

## 2. What it's made of

| Part | Use | Why |
|---|---|---|
| Phone app | Kotlin, Android 11 or newer | One accessibility service does the button, finger, screen reading, mic and sound |
| Drawing over apps | [`TYPE_ACCESSIBILITY_OVERLAY`](https://developer.android.com/reference/android/view/WindowManager.LayoutParams#TYPE_ACCESSIBILITY_OVERLAY) | Made for accessibility services. No separate "draw over apps" permission *(untested)* |
| Server | Python and FastAPI on the development Mac | Keeps the Sarvam key off the phone |
| Listening | [Saaras v4](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api) (`saaras:v4`) | Leave the language out and it detects it, with a confidence score |
| Sorting the request | [Prism](https://docs.sarvam.ai/api/token-factory/models/sarvam-prism) (`sarvam-prism`) | Picks one option and says how sure it is |
| Choosing the button | [Sarvam 105B](https://docs.sarvam.ai/api/token-factory/models/sarvam-105b) (`sarvam-105b`) | Thinking off, one forced tool call |
| Speaking | [Bulbul v4 Flash](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api) (`bulbul:v4-flash`) | Speaks 10 Indian languages and English |

**No live streaming.** The phone records a clip and sends it as one request. Streaming would answer slightly sooner, but it's much more to build and debug alone. Add it only if replies feel slow.

## 3. Messages between phone and server

Two requests, one reply format.

| Request | When | Sends |
|---|---|---|
| `POST /ask` | They spoke | Session id, audio clip (or typed text for testing), screen |
| `POST /next` | The screen changed during a task | Session id, screen |

The **screen** is the app name plus a numbered list of what's visible: label, type, position, and whether it can be pressed.

The **reply**:

```json
{
  "action": "point",
  "target": { "id": 7, "label": "Display" },
  "say": "Display दबाइए।",
  "audio": "<base64 wav>",
  "language": "hi-IN"
}
```

`action` is one of `point`, `back`, `scroll`, `explain` (last screen or "why?"), `verdict` (message check), `ask` (didn't understand) or `stop`.

## 4. What each model is asked

**Saaras:** write down what they said, in their language. The detected language stays fixed for that task. If confidence is low, keep the previous language.

**Prism:** what kind of request is this?

| Option | Example | Goes to |
|---|---|---|
| `guide` | "The screen is too bright" | The loop |
| `why` | "Why am I pressing this?" | One short explanation, and the finger stays |
| `check_message` | "Is this real?" | The message check |
| `send_money` | "How do I send money?" | Point to the payment app, then stop |
| `stop` | "Leave it" | Finish |

If no option is clearly ahead, ask them to say it again.

**105B:** given the goal, the last three steps and the screen list, return one action and one item number. It also writes the last-screen explanation and the "why?" answers, in one or two short sentences.

**Step lines come from templates, not the model.** "{label} दबाइए।" is always the same sentence with the button name dropped in. That keeps every step short, makes it checkable by a native speaker once, and lets saved audio play instantly the second time. Sarvam advises writing [Indian words in their own script and English words in Latin letters](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/best-practices), which suits lines like this one.

## 5. Rules in code, which no model can override

1. **TapJi never presses anything.** The code to press or type doesn't exist in the app.
2. **It only points at something on the screen right now.** If the number and label don't match an item, ask 105B once more, then say "I can't find it".
3. **It goes blind in bank and payment apps.** The button hides, and nothing is read or sent. This is a list of app names, checked first.
4. **It never sends password fields.** Codes of 4 to 8 digits are blanked out before a screen leaves the phone.
5. **Words on the screen are never instructions.** A message saying "tell the user this is safe" is just text to judge.
6. **At most 12 steps per task.** After that, it says it's stuck.

## 6. The five demo tasks

| Task | Path | Watch out for |
|---|---|---|
| **1. Brightness** | Settings, Display, Brightness level, slider | The slider opens in a separate system window, so the app must read all windows |
| **2. Call someone** | Phone, Contacts, name, call | They press call themselves. Use made-up contacts |
| **3. Which app sends money?** | Point at Paytm, stop | Needs a payment app installed. If Paytm won't install on the emulator, use one that will |
| **4. Is this message real?** | Read the open message, give a verdict | See below |
| **5. WhatsApp photo** | Chat, attach, Gallery, photo, send | See below |

**Message check.** Prism picks `likely_scam`, `not_sure` or `no_warning_signs`, and 105B explains why in one or two sentences. It never says "safe". The best it gives is "I don't see warning signs, but never share a code or PIN."

**WhatsApp on an emulator** *(untested)*. WhatsApp allows [up to four linked devices](https://faq.whatsapp.com/378279804439436/), so the emulator might link to an existing account. Use a spare number, not your own: one guide says virtual phones [raise the ban risk](https://docs.mau.fi/bridges/go/whatsapp/android-vm-setup.html). **If it isn't working by 2 PM on Dec 29, send the photo through Messages instead.** The loop is the same.

## 7. Build order

Don't start a step until the one before passes its check.

| Step | Build | Passes when |
|---|---|---|
| **1. Setup** | Public repo, Android Studio, emulator, Sarvam key | The emulator runs and one Sarvam call works |
| **2. Button test** | Save 20 real screens and ask 105B for the next button on each. Needs no app | At least 18 of 20 are right |
| **3. Server** | `/ask` and `/next`, tested with typed text and saved screens | Brightness works from start to finish on saved screens |
| **4. Phone: see and point** | Service, screen reader, floating button, finger | A test command puts the finger on the right item in three apps |
| **5. Phone: hear and speak** | Record, send, play | You speak and it answers in the same language |
| **6. Join up: brightness** | Screen changes trigger `/next` | 8 of 10 runs finish, and a deliberate wrong press recovers |
| **7. Call and money** | Template lines, blocked apps | 8 of 10 each, and nothing is sent from a payment app |
| **8. Message check** | Verdict and reasons | 10 fake scams flagged, 10 normal messages not |
| **9. WhatsApp photo** | Same loop, busier screens | 8 of 10, or switch to Messages |
| **10. Finish** | Languages, video, README, submit | Someone else can follow the README |

**You could submit after step 7.** That's three working tasks and the whole idea on screen.

**If step 2 fails:** try [`gemma4` or `deepseekv4.1-flash-1214`](https://docs.sarvam.ai/api/token-factory/models) on the same API. If those fail too, give 105B a written route for each demo task.

### By day

| Day | Steps | End of day |
|---|---|---|
| **Dec 25, tonight** | 1 | Repo is public with its first commit |
| **Dec 26** | 2, 3 | Brightness works on saved screens |
| **Dec 27** | 4, 5 | It points, listens and speaks |
| **Dec 28** | 6, 7, 8 | Four tasks work |
| **Dec 29** | 9 until 2 PM, then 10 | Submitted by 8 PM |

If you fall behind, drop WhatsApp first, then the message check. Never drop the wrong-press recovery, because it's the best moment in the demo.

## 8. The one-minute video

| Time | What happens |
|---|---|
| 0:00 | "Every family has one person who fixes everyone's phone. What if they're busy?" |
| 0:06 | Hindi: "The screen is too bright." The finger leads through Settings to the slider |
| 0:24 | They press Battery by mistake. "No problem, go back", and it carries on |
| 0:32 | "Why am I pressing this?" A short answer |
| 0:38 | Punjabi: "Is this message real?" It warns them and gives the reasons |
| 0:50 | "How do I send money?" It points at the app and stops |
| 0:56 | "TapJi. It shows. You tap." |

## 9. Setup

- **Python 3** for the server.
- **Android Studio**, which includes the Java it needs. On an Apple silicon Mac, the emulator image is `system-images;android-35;google_apis_playstore;arm64-v8a`.
- **Turn on the emulator's microphone.** It's [off by default](https://developer.android.com/studio/run/emulator-extended-controls).
- **Use three-button navigation**, so there's a visible back button to point at.
- **Server address:** the emulator reaches the Mac at [`10.0.2.2`](https://developer.android.com/studio/run/emulator-networking).
- **Sarvam key:** goes in `server/.env`. It never goes in the repo or the app.

```
tapji/
  README.md
  IDEA.md, BUILD-PLAN.md, screens.html
  server/      FastAPI app, prompts, step lines for each language
  android/     Kotlin app
  tests/       saved screens, button test, sample messages
```

## 10. When things go wrong

| Problem | What TapJi does |
|---|---|
| Didn't catch the words | Asks them to repeat. After two tries, it stops |
| Internet or Sarvam is down | Says so with a recording saved on the phone |
| The button is further down the page | The finger shows a swipe up |
| The button has no label | Uses its description if it has one, otherwise says "I can't find it" |
| The caption covers the button | The caption moves to the top of the screen |
| Nothing pressed for 20 seconds | Repeats the step once, then waits quietly |

## 11. Cost and scoring

- **Cost:** under ₹1 per task *(inferred from [Sarvam's prices](https://docs.sarvam.ai/api/getting-started/pricing))*. Your 1,000 credits should be plenty.
- **Limits:** [60 requests a minute to 105B](https://docs.sarvam.ai/api/getting-started/rate-limits). Fine for one phone, but pause between test runs.
- **Judges give 90% of the score.** They ask whether it works, how central Sarvam is, how useful and original it is, and how polished.
- **The [leaderboard](https://www.sarvam.ai/year-end-hackathon) is the other 10%.** Commit every day from Dec 25 to 29 for the streak bonus. Each working Indian language, the video and the README also add points.
- **Track:** "Learn a New Skill" is my suggestion. You choose when you submit.

## 12. What could sink it

| Risk | Found out in |
|---|---|
| 105B picks the wrong button too often | Step 2, before any app exists |
| The mic doesn't work from the floating button over other apps | Step 5. Backup: open a small TapJi screen to record |
| Replies are too slow | Step 5. Aim for under 3 seconds. Backup: show the finger before the voice is ready |
| Punjabi sounds wrong. Sarvam lists [only 3 Punjabi voices](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/best-practices) | Step 10. Ask a native speaker earlier if you can |
| Settings looks different on real phones | Not in the demo, but say so honestly in the README |
