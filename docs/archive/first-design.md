# TapJi's first design (retired)

> **Status: retired on 26 December 2026. It didn't work well enough for a real person.**
> Nothing here describes how TapJi works today. It's kept so we remember what we tried and why it failed.
> The code as it stood is under the git tag [`first-design`](https://github.com/PranavSingla101/tapji/tree/first-design).

## The idea

Break the job into small choices, and let a fast model make each one by picking from a fixed list. Hand-written rules would hold it all together. The hope was that a model that can only pick from a list can't make things up.

## How it worked

1. **Hear.** Saaras v4 turned speech into words.
2. **Sort.** Sarvam Prism put what they said into one of nine boxes: guide, why, next, finished, not working, check a message, send money, stop or unclear.
3. **Read.** The app listed the buttons and words that Android reports for the screen.
4. **Pick.** Prism chose one button from that list, or "none", with a probability. A second question asked whether this page was a menu, the right page or the wrong one.
5. **Decide.** Rules in `guide()` turned that into a step: point, slide, go back or give up. They used cut-off scores, a list of dead ends, and a count of how often each button had been suggested.
6. **Speak.** Bulbul read out a hand-written line such as "Display दबाइए।"

Sarvam 105B wrote the longer explanations, and Sarvam Translate covered the languages we hadn't written lines for.

## What failed

These come from the first real voice sessions on 25 December.

| What happened | Why |
|---|---|
| YouTube showed "Update available". TapJi was told so three times. It said "say that again" once and checked for a scam twice. | "This is asking me to update" fits none of the nine boxes. It couldn't talk about what was on the screen. |
| It opened Rahul's chat, then went round in circles between "Rahul" and "Go back". | It matched words to the goal and had no idea what was already done. The name was on the screen, so it pointed at it again. |
| It never pointed at the box for typing the message. | Android's description of that page leaves the box out, and that description was all TapJi could see. |
| It got stuck in the wrong part of Settings, going in and back out. | It chose from the few buttons on screen without knowing what was further down the list. We patched this with dead ends and list memory. |
| "Done" and "it's lower now" were taken as new requests. | One short sentence was sorted with very little of the conversation around it. |

Speech recognition wasn't the problem. It heard these requests correctly.

## The numbers

Its own tests looked good: 45 of 45 phrases sorted correctly, 26 of 28 buttons picked correctly, and 3 out of 3 on brightness, text size, calling and scam checks. It still failed in real use, because **those tests only covered tasks we had designed for.**

On 18 single steps that included the real failures, it got **14 right**. One larger model that saw the goal, the history and the screen together got about 17.

## What we learned

- **Picking isn't thinking.** Matching a button to a goal works until something unexpected is on the screen, and on a real phone something usually is.
- **Every fix added a rule.** Cut-off scores, dead ends and second looks each solved one case and made the next one harder to follow.
- **It needs to know what's been done.** Most of the loops came from having no memory of the task.
- **Android doesn't describe everything.** Some apps leave out the very thing you need.
- **Test with real failures.** Passing tests on planned tasks told us very little.

## What we kept

- The floating button, pointing finger and spoken steps, and the rule that TapJi never presses anything.
- Saaras for hearing, Bulbul for speaking, and Translate for other languages.
- Prism for scam checks, where a fixed set of answers is the right fit. It flagged 10 of 10 scam messages in our test and called none of the 10 ordinary ones a scam.
- Memory of what has scrolled past in a list.
- The safety rules written in plain code: hiding in bank and payment apps, and blanking out codes.

## What we dropped

- The nine boxes.
- Picking a button by probability, and the "menu, right or wrong page" question.
- The rules in `guide()` for dead ends, second looks and cut-off scores.
