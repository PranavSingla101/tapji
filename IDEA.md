# TapJi: a phone guide for parents

**In one line:** a parent says their problem in their own language, and the app takes them there screen by screen, showing what to press.

See [screens.html](screens.html) for how it looks and [BUILD-PLAN.md](BUILD-PLAN.md) for how it gets built.

## How it works

1. A round mic button floats over every app.
2. The parent taps it and says the problem: "The screen is too bright." They don't need to know the setting's name.
3. The app looks at the screen they're on and starts from there. If they're already in Settings, it doesn't send them back to the start.
4. A finger points at the next thing to press, and a voice says it in one short line: "Press Display."
5. The parent presses it. The app sees the new screen and points at the next thing.
6. On the last screen, it explains the control: "Slide left for less light, right for more."

## Decided

| Question | Decision |
|---|---|
| What's it called? | **TapJi**: "tap", said politely |
| Who taps? | The parent, always. The app never taps for them |
| Who is it for? | Any parent, from one who only knows the basics to one changing settings. Same app, no setup questions |
| How much does it say? | Just the step. It explains more on the last screen, or when they ask "why am I pressing this?" |
| How does it point? | A pointing finger. The rest of the screen stays normal |
| How do they ask? | A floating button, from inside any app |
| What if they press the wrong thing? | "No problem", then it carries on from the screen they're on. It never says "wrong" |
| "Is this message real?" | They open the message and ask. It answers likely scam, not sure or no warning signs, and says why |
| Payments | It shows which app sends money, such as Paytm, and stops there. No sending, amounts or PINs |
| Language | It replies in whatever they speak |
| Device | Android phone, built and filmed on an emulator |

## Must work in the demo

In build order, easiest first:

1. **Change brightness.** Proves the whole loop.
2. **Call someone.** The same loop in the Phone app.
3. **Which app sends money?** One step, then it stops.
4. **Is this message real?** A fake electricity-bill text.
5. **Send a photo on WhatsApp.** Last, because WhatsApp may not work on an emulator.

These aren't five separate builds. All but the message check use the same loop: read the screen, choose the next button, point, wait.

## Assumptions so far

- It picks up the language from their first sentence and keeps it for that task, so one short word can't switch it.
- It reads button names exactly as they appear on the phone. If the phone is in English, it says "Display" inside a Hindi sentence.
- If it can't find the right button, it says so. It never points at a guess.
- The floating button hides inside bank and payment apps.
- It never says a message is safe or "looks fine", only that it sees no warning signs. If it's wrong, "safe" could cost them money.
- Hackathon track: "Learn a New Skill".

## Still to check

- [ ] Does WhatsApp sign in and run on the emulator? If not, use a photo sent through Messages instead.
- [ ] Does Sarvam's model choose the right button often enough?
- [ ] Is the Punjabi wording and voice right? Ask a native speaker.
