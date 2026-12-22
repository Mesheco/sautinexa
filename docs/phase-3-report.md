# Phase 3 report: language intelligence

22 December 2026, version 0.3.0

## What is new

- **Automatic language.** SautiNexa finds out whether each line is English or Kiswahili. If the
  speaker changes language, even without a pause, a new line starts.
- **EN or SW beside each line**, with a question mark when it is not certain.
- **A delete button** for wrong lines.
- Short phrases are heard more reliably, because both models now get a little silence around them.

You can still choose "English only" or "Kiswahili only".

## How accurate it is

We measured this with FLEURS recordings, in which people read news-style sentences aloud. The
Kiswahili speakers are Kenyan. The settings were chosen on one set of recordings, and the results
below come from a different set.

| Test | Language found correctly |
| --- | --- |
| 40 English sentences | 40 |
| 40 Kiswahili sentences | 38. In the other 2, a foreign name at the start became its own English line |
| 40 short pieces of English, 1 to 4 seconds, cut mid-sentence | 39. In the other, nothing was written |
| 40 short pieces of Kiswahili, the same way | 37. In 2, nothing was written, and 1 was called English |
| 24 recordings joined from English and Kiswahili sentences, with 2 or 3 parts | All 24 were split into the right languages in the right order |

| Automatic listening | Wrong words per 100 | Same recordings, language chosen by hand |
| --- | --- | --- |
| English, 867 words | 9.7 | 9.7 |
| Kiswahili, 677 words | 25.1 | 25.0 |
| Joined recordings, 840 words | 15.1 | Not possible |

So finding the language automatically cost almost no accuracy in this test.

**This is not yet proof for a real sermon.** The joined recordings use a different voice for each
language, and whole sentences. A preacher who mixes languages uses one voice and may change for only
a word or two. A single borrowed word, such as "sermon ya leo", stays in the line around it on
purpose. We had no recordings of real mixed speech or of Kenyan-accented English.

## Speed

With two tests running at once on our 4-core test computer, automatic listening was 2.4 times
faster than speech for English and 4.0 times for Kiswahili. "English only" was 4.9 times. English is
slower in Automatic because both models listen to it. A computer less than half as fast as ours may
fall behind during long English speech. The dashboard shows this, and no words are lost.

## Test results

All of this ran on Linux with Python 3.13.18, Node.js 22.24.0 and Chrome. **Version 0.3.0 has not been
run on Windows or with a real microphone.** Chrome was given a recording in place of a microphone.

| Check | Result |
| --- | --- |
| Backend tests, including the real speech models | 72 of 72 passed |
| Dashboard tests | 15 of 15 passed |
| Python style check, TypeScript check and dashboard build | Passed |
| Put 0.3.0 over a 0.2.0 folder with a church, a service and two lines | All were still there |
| Listened in Chrome to 8 sentences that changed language 5 times | 8 lines, each in the right language, still there after a refresh, with no browser errors |
| Deleted a line in Chrome | It was gone, and the others stayed |

## Known limitations

- **Several people talking at once can still produce wrong lines.** In 9 of 10 mixtures of seven
  voices, something was written. Steady noise, a hum, a musical chord and clapping sounds gave no text.
- "English only" can still invent text from Kiswahili. It did so for 6 of 36 pieces, some of them
  Kiswahili words in English spelling. Automatic avoids most of this.
- A very strong accent could make English look like Kiswahili. If that happens, choose "English only".
- "Unsure" marks are a guide. They are not a measured probability.
- Only English and Kiswahili are supported. Any other language is written as one of the two.
- Lines can be deleted but not corrected.
- Singing is not tested.

## Next task

Try Automatic with your own voice, changing between English and Kiswahili. A recording of a real
service, used with permission, would show what to improve. Then Phase 4, finding scripture. It needs a
decision about which Bible translations SautiNexa may legally use.

## Update 0.4.1: broken Kiswahili lines

**The problem.** On lyn's Windows PC, some lines were `<unk>`, or had lost their vowels, such as
"v wdm w". We could make the same kind of line by adding echo and noise to Kiswahili recordings.

**The cause.** The Kiswahili model knows 1,600 languages. When the sound is unclear, it sometimes takes
Kiswahili for a language with another alphabet, such as Telugu or Arabic. SautiNexa allows only Latin
letters, so just a few loose letters were left. We saw this by running the unchanged model on the
same sound. We did not have the sound from lyn's PC, so this is the likely cause there, not a proven
one.

**The fix.** If a piece of text has too few vowels or letters, the model listens again, this time
after a short example of clear Kiswahili. The better of the two texts is used. If neither has real
words, no line is written, and the dashboard says that something was left out.

| Kiswahili pieces, 2 to 6 seconds, with heavy echo and noise added | Before | After |
| --- | --- | --- |
| Letters that match the sentence, in the 25 pieces that looked wrong (of 240) | 143 | 366 |
| Pieces among those 25 that became mostly readable | - | 9 |
| Pieces left out, because no real words were found | 4 | 3 |

These pieces were also used to design the fix. On 300 other pieces, half Kiswahili and half English,
with lighter echo and noise, 23 looked wrong. One got a clearly better line, 1
English line that was missing appeared, 2 were left out, and the rest changed little or not at all.

**What this does not fix.** Unclear sound still gives wrong words, and some broken lines can remain. A
microphone close to the speaker, or a cable from the church mixer, helps more than any setting.
A second listen takes extra time, but only for the pieces that look wrong.

Backend tests: 240 of 240 passed. Dashboard tests: 23 of 23 passed. This ran on Linux, not Windows.
