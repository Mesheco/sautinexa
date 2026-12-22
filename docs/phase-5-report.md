# Phase 5 report: projecting scripture

22 December 2026, version 0.5.0

## What is new

- **A projector window** that fills the second screen. It follows the dashboard live.
- **Project** beside each approved passage. **Approve and project** does both in one press, but only
  when SautiNexa did not have to guess.
- **Slide controls:** next and previous slide or verse, hide the text, and clear the screen. A small
  picture shows what the congregation sees.
- **Long passages** are divided into slides, at punctuation where possible. No word is changed.
- **Design for each church:** five colour themes, your own background picture, three fonts, three
  text sizes, and a logo.
- **An OBS view** that lays the verse over a live stream, on a see-through page.
- **Word search:** type words instead of a passage to find the verses that have them.
- **A record** of each passage that was shown, and when, ready for the sermon records in Phase 6.

Also fixed: a quotation was sometimes missed when ordinary talk came just before it. In a test with
the first 12 words of 80 English verses, each after three everyday sentences, 74 were found before
and 80 after. For Kiswahili it was 80 both times.

## What protects the screen

- Only an approved passage can be projected. The backend refuses anything else.
- Listening, new passages and changing the Bible cannot change the slide.
- A passage that is on screen cannot be un-approved until it is cleared.
- If the slide changed after the operator last saw it, Next and Previous are refused.
- If the connection drops, the projector keeps its last slide. When SautiNexa starts again, the
  screen is empty.

## Test results

All of this ran on Linux with Python 3.13.18, Node.js 22.24.0 and Chrome. **Version 0.5.0 has not been
run on Windows, with a real projector, or inside OBS.**

| Check | Result |
| --- | --- |
| Backend tests, including the real speech models | 269 of 269 passed |
| Dashboard tests | 32 of 32 passed |
| Python style check, TypeScript check and dashboard build | Passed |
| Divided every chapter of all five Bibles at each text size | Every word was kept |
| Three long passages at every size and font, on wide and square screens | Nothing was cut off |
| Pressed Next in Chrome | The projector window changed in less than a tenth of a second |
| Full screen, in Chrome | Worked, and the instructions disappeared |
| Listened to computer-spoken scripture while a verse was projected | Both passages were found, and the slide did not change |
| Stopped and started the backend while projecting | The slide stayed, then the screen was empty |
| Put 0.5.0 over 0.4.0 with a church, a service and an approved passage | All were still there |

## Known limitations

- Moving the window to the projector by itself was not tested, because our test computer has one
  screen. If it does not move, drag it there.
- The preview is always wide (16:9). On a square projector, lines break in other places.
- The slides show scripture only. Songs need lyrics that you have permission to use.
- There is no separate screen for the preacher yet.
- The projector and OBS must be on the same computer as SautiNexa.
- The backend does not check whether you may use a picture. Use your own, or licensed ones.

## Next task

Try it on your computer, with a projector if you have one. Then Phase 6: sermon records, search,
summaries and export.
