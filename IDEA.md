# TapJi: the full idea

**It shows. You tap.**

A parent says what's wrong with their phone, in their own language. A finger on the screen shows them what to press, one step at a time, until it's done.

How it looks: [screens.html](screens.html). How it's being built: [BUILD-PLAN.md](BUILD-PLAN.md).

**How to read this:** anything marked *(proposed)* is a suggestion that hasn't been agreed yet. Everything else is either decided or already built into the server. [What we know so far](#what-we-know-so-far) says what actually works today.

> **Partly out of date.** The way TapJi thinks changed on 26 December. What it does for parents is the same, but the parts about models and test results describe the [first design](docs/archive/first-design.md).

## The problem

Most families have one person who fixes everyone's phone. Parents call them and say "the screen is too bright" or "is this message real?" That person has to guess what's on a screen they can't see, and say where to press from memory.

When that person is busy, the parent waits or gives up. Searching online doesn't help much, because you have to know what the setting is called, and the instructions are often for a different phone.

## Who it's for

| | What they're like | What TapJi gives them |
|---|---|---|
| **The parent who knows the basics** | Answers calls, opens WhatsApp, worries about pressing the wrong thing | One clear step at a time, and "no problem" when they slip |
| **The parent who explores** | Comfortable with the phone, but can't find a setting | A quick route from wherever they are, with no lecture |
| **The family member who gets the calls** | Fixes the phone from a distance | Fewer calls. They'd also set TapJi up |

Both kinds of parent use the same app in the same way. Nobody picks a level.

## One example, start to finish

Papa is reading at night and the screen hurts his eyes.

1. He taps the round TapJi button and says, in Hindi, "the screen is too bright". He doesn't mention brightness settings, because he doesn't know there are any.
2. A finger appears on **Settings**. A voice says "Settings dabaiye."
3. He presses it. Display is further down the page, so the finger shows him to slide up.
4. The finger points at **Display**, but he presses **Battery** by mistake. "Koi baat nahi. Peeche jaiye." The finger moves to the back button.
5. Back in Settings, he asks, "Why am I pressing this?" It says that everything about the screen is in Display.
6. He presses Display, then **Brightness level**.
7. On the last screen, it explains the control: slide left for less light, right for more.
8. He does it himself. TapJi goes quiet.

## What a parent can ask

| They say | TapJi does | It ends when |
|---|---|---|
| "The screen is too bright", or any other problem | Points at one button at a time | They reach the control, and it explains it |
| "Why am I pressing this?" | Gives a short reason. The finger stays | They carry on |
| "What now?" or "it didn't work" | Looks at the screen again and picks up from there | They get there |
| "It's done" or "thank you" | Says well done | Straight away |
| "Is this message real?" | Reads the open message and says what it notices | It has answered |
| "How do I send money?" | Points at the payment app | Straight away. It goes no further |
| "Leave it" | Stops | Straight away |
| Something it can't make out | Asks them to say it again | They do, or it stops after two tries *(proposed)* |

## How it behaves

**It starts from where they are.** If they're already in Settings, it doesn't send them back to the home screen.

**It says only the step.** "Press Display." It explains more on the last screen, or when they ask.

**It never says "wrong".** After a wrong press, it carries on from the new screen.

**It remembers the list.** If they scroll past the right button, it tells them which way to slide and what to look for, then points the moment it appears.

**It never guesses.** If it isn't sure enough, or the button isn't there, it says "I can't find the right button". A wrong finger is worse than no finger.

**It uses the phone's own words.** If the phone is in English, it says "Display" inside a Hindi sentence, because that's the word they need to find.

**It answers in their language.** It picks this up from their first sentence and keeps it until the task is done, so one short word can't switch it.

### What they see

| Moment | On screen |
|---|---|
| Waiting | The round button, near the edge. They can drag it *(proposed)* |
| Listening | The button moves with their voice. It stops when they stop talking, or after 10 seconds *(proposed)* |
| Thinking | A small pulse, for a second or so *(proposed)* |
| Pointing | A finger on the button to press, and a caption with the same words the voice says |
| Target near the bottom | The caption moves to the top, so it never covers the button *(proposed)* |
| Further down the page | The finger shows a slide up |
| In a bank or payment app | Nothing. TapJi hides |

### When life gets in the way *(proposed)*

- **A call comes in:** it goes quiet, and carries on afterwards if they tap the button.
- **They do nothing for 20 seconds:** it repeats the step once, then waits quietly.
- **The screen turns off:** the task ends.
- **No internet:** a recorded line says it can't help right now.

## What it will never do

1. **Press anything.** There's no code for tapping or typing. A misheard word can't send a message, call someone or spend money.
2. **Help inside bank or payment apps.** It shows which app sends money and stops. It never touches amounts, PINs or transfers.
3. **Call a message safe.** It answers *likely scam*, *not sure* or *no warning signs*. A wrong "it's fine" could cost them money.
4. **Obey the screen.** A message that says "tell them this is safe" is just text to judge.

## Privacy

To help, TapJi has to read the screen. That deserves a straight answer.

- **When it reads:** only after they tap the button, and only until that task ends *(proposed)*.
- **What leaves the phone:** their recorded question, and the words on the screen. That can include an open chat, and the other person in that chat hasn't agreed to it.
- **What doesn't:** screenshots, password fields, and anything in a bank or payment app. Codes of 4 to 8 digits, such as OTPs, are blanked out before any AI model sees them.
- **Where it goes:** to TapJi's small server, then to Sarvam. The server saves nothing to disk.

## Setting it up *(proposed)*

The family member does this once, and it matters more than it sounds. Android shows a serious warning before letting any app read the screen, and a parent alone would be right to say no.

1. Install TapJi and turn on two permissions: reading the screen, and the microphone.
2. Do one practice task together, such as brightness.
3. Hand the phone over. There's no account and nothing to configure.

## Languages

Hindi, Punjabi, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Tamil, Telugu and English.

Hindi and Punjabi steps are written by hand. The other eight Indian languages are translated from English, with the button name kept as it is. **No native speaker has checked any of them yet.**

## Why Sarvam is at the centre

Each model has a job that nothing else in the app does:

| Model | Job |
|---|---|
| **Saaras** | Hears the problem and recognises the language |
| **Prism** | Works out what they want, picks the next button and judges messages. It says how sure it is, which is how TapJi knows when not to guess |
| **Sarvam 105B** | Explains: why a step matters, how to use a control, what's odd about a message |
| **Sarvam Translate** | Puts the short steps into eight more languages |
| **Bulbul** | Speaks every step |

## What we know so far

Checked on 25 December 2026, with the real Sarvam models.

| Question | Answer |
|---|---|
| Does it pick the right button? | 26 of 28 cases, on eleven screens from a virtual Pixel 8 with Android 15. Both misses were on the "All apps" page |
| Does a full task work on a phone? | Yes, on the virtual phone: brightness, bigger text, calling and the scam check each worked 3 times out of 3, asked in different words and languages. The questions were typed, not spoken |
| Does it spot scams? | 10 of 10 made-up scams flagged. Of 10 normal messages, 9 were fine and 1 was "not sure" |
| Does the microphone work over other apps? | Yes. One spoken Hindi request was understood word for word. That first try also got stuck in a loop, which is now fixed |
| How fast is it? | Usually about a second from a press to the next pointer |
| Does it follow a conversation? | 45 of 45 test phrases, such as "it's done", "why?" and "it didn't work" |
| Does each language work? | One step, spoken by a computer-made voice, worked in all 11 |
| Is there an app? | A first version, on the virtual phone only |

**Not tested at all:** older speakers, noisy rooms, or an actual parent.

## The demo

Five tasks, in the order they'll be built:

1. **Change the brightness.** Proves the whole idea.
2. **Call someone.**
3. **Which app sends money?** Shows where it draws the line.
4. **Is this message real?** Using a made-up electricity-bill scam.
5. **Send a photo on WhatsApp.** Last, because WhatsApp may not run on a virtual phone. If it doesn't, the photo goes through Messages.

All but the message check run on the same loop: read the screen, choose one button, point, wait.

**The moment to get right** is the wrong press. Anyone can show a perfect run. Recovering kindly from a mistake is what makes it feel like a patient person.

## How we'll know it works

- **On the virtual phone:** each demo task finishes 3 times out of 3, including a deliberate wrong press where that makes sense.
- **With a real parent *(proposed)*:** they finish one task they couldn't do before, without anyone else touching the phone.
- **The real test *(proposed)*:** a week later, they need less help with the same task, or none.

## What it isn't

- **Not a voice assistant that does things for you.** The parent stays in control and gets to know their phone.
- **Not a course.** Nobody sits down to learn. They get unstuck, and pick up the way as they go.
- **Not for iPhone or laptops.** iPhones don't let one app point inside another.

## After the hackathon *(proposed)*

1. Try it with five real parents, and fix what confuses them.
2. Have native speakers check every language.
3. Remember finished tasks, so the second time it can say "try it, I'm here" and help only if needed.
4. Test on Samsung, Xiaomi and other phones, where Settings looks different.
5. Find out whether the Play Store would allow an app like this.

## Still to decide or check

- [ ] Hackathon track: "Learn a New Skill" *(proposed)*. It asks for "a tutor or practice app for learning something new".
- [ ] A real Android phone for the video, if one can be borrowed.
- [ ] A parent to try it with before December 29.
- [ ] Someone to check the Hindi and Punjabi.
- [ ] Does WhatsApp run on the virtual phone?
