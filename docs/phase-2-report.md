# Phase 2 report: audio and transcription

22 December 2026, version 0.2.0

## What works

- Choose a microphone or mixer and a language, press Start listening, and read the words live.
- English and Kiswahili speech becomes text on the computer itself, with no internet.
- Every line is saved with its service and the time it was spoken.
- The dashboard warns about a blocked, silent or unplugged microphone, and shows how far behind it is
  if the computer is too slow.
- If the page is closed by accident, the words already spoken are still written and saved.

## How accurate it is

We measured this with recordings from FLEURS, a public set in which people read news-style sentences
aloud. The Kiswahili speakers are Kenyan. "Wrong words" is the word error rate: words that were
wrong, missing or added, for every 100 words spoken.

| Language | Recordings | Wrong words per 100 | Wrong letters per 100 | Speed on our test computer |
| --- | --- | --- | --- | --- |
| English (Whisper base) | 40, 774 words | 11.8 | 5.7 | 6.5 times faster than speech |
| Kiswahili (Omnilingual 300M) | 30, 589 words | 24.6 | 6.7 | 4.3 times faster than speech |

These are small tests of clear, read speech. **They say nothing yet about a real sermon**, with
echo, music, a crowd, or two languages in one sentence. Expect more mistakes there. Many Kiswahili
errors are one letter, such as "mda" for "muda". Names of people and places are often wrong.

Kiswahili text has no capital letters or punctuation, because that model does not write them.

### Why Kiswahili has its own model

Wrong words per 100, in quick tests on the first 8 to 15 of the same Kiswahili recordings:

| Model | Wrong words per 100 |
| --- | --- |
| Whisper base | 110 |
| Whisper small | 82 |
| Whisper turbo, much larger | 31 |
| Omnilingual 300M, the one we use | 22 |
| Omnilingual 1B, larger and slower | 16 |

The number can pass 100 because added words count too. The tests used slightly different numbers of
recordings, so read this as a guide only.

For English, Whisper small made 10.5 errors where base made 13.6 to 15.7 in similar quick tests. To
try it, set `SAUTINEXA_ENGLISH_MODEL=small` in `backend\.env` and run setup again (640 MB).

## Test results

All of this ran on Linux with Python 3.13.18, Node.js 22.24.0, PowerShell 7.5.4 and Chrome.
**Version 0.2.0 has not been run on Windows or with a real microphone.** Chrome was given
recordings in place of a microphone.

| Check | Result |
| --- | --- |
| Backend tests, including the real speech models | 42 of 42 passed |
| Dashboard tests | 11 of 11 passed |
| Python style check, TypeScript check and dashboard build | Passed |
| Updated a 0.1.0 folder that held a church and a service | Both were still there |
| Listened to Kiswahili and English recordings in Chrome for over a minute each | Lines appeared live and were saved, with no browser errors |

Problems that this testing found, now fixed: soft first words were cut off, very short phrases were
misheard, and a few Kiswahili words were written in Arabic letters.

## Known limitations

- The operator chooses the language. It is not detected, and mixed speech is not tested.
- Words appear after a pause, not while a sentence is being spoken.
- Singing and music may produce wrong text.
- Lines cannot be corrected or deleted yet.
- One computer can listen to one microphone at a time.
- There is still no sign-in, and the database file is not encrypted.

## Next task

Try it on Windows with a real microphone, then with a recording or live sound from a church service.
Those results decide what Phase 3 (language intelligence) should improve first.

## Update 0.2.1: invented lines

**The problem.** On the first Windows test, with English selected, the transcript repeated "I'm not
going to do it" many times. Nobody confirmed what was being said at that moment. We got the same
kind of text by playing Kiswahili to the English model. Whisper turns whatever it hears into
fluent English, and sometimes gets stuck repeating a phrase.

**The fix.** With English selected, each piece of speech is now checked. If it does not sound like
English, or a phrase is repeated, the Kiswahili model listens to the same sound. The text is left
out if that model hears Kiswahili, or if the repetition is too fast to be spoken. The dashboard
says that something was left out. Repetition alone is never a reason to remove text.

| Sound, with English selected | Result |
| --- | --- |
| 12 Kiswahili sentences | No invented English was kept |
| 26 pieces of Kiswahili, 1 to 4 seconds, cut mid-sentence | 6 gave invented English |
| 32 short English pieces, and 22 English sentences with added echo and noise | All were kept |
| 30 computer-spoken phrases in two ordinary voices, most repeated ("Praise the Lord" five times) | All were kept |
| The same 15 phrases in a Kiswahili computer voice, a very strong accent | 13 were kept |
| 12 kinds of noise without speech | No text |
| 15 mixtures of seven people talking at once | 7 still gave wrong English |

So a crowd talking near the microphone can still produce wrong lines, and so can a very short
Kiswahili phrase. No recording of Kenyan-accented English was tested.

Backend tests: 53 of 53 passed. Dashboard tests: 12 of 12 passed. This ran on Linux, not Windows.
English needs a little more computer time than before: 4.4 times faster than speech on our test
computer, in one short check.
