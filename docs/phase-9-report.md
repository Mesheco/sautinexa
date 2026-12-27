# Phase 9 report, part 1: installer and pilot

23 December 2026, version 0.11.1. Updated 27 December 2026 for 0.14.0

## What is new

- **A Windows installer.** It needs no Python, Node.js or commands, and copies the records from
  `C:\Projects\sautinexa` the first time.
- **Check accuracy:** read a known text aloud, and SautiNexa counts its own mistakes. After a service, it
  shows speed, processor and memory use, and how many passages were right.
- **Correct a transcript line.** What SautiNexa first wrote is kept beside it.
- The computer and the projector do not fall asleep while the installed SautiNexa is open.
- One new library, psutil, and three new tables.

## A mistake that the new test found

"Isaya sura ya arobaini mstari wa thelathini na moja" (Isaiah 40:31) was shown as Matthew 5:31, marked "Check
this one". The speech model had written "aroba ini", so the chapter was not understood, and the verse was put
in the chapter from before. Now "aroba ini" is understood, and a chapter that is not understood never means
the one before.

## What the first test on a real Windows computer showed (0.11.1)

The first person to read the English text had 19 of 127 words wrong. 14 of those were the opening, up to the
middle of the third sentence. SautiNexa threw away everything said between pressing Start and "Listening…".
On our test computer, the first opening of the speech models took 19 seconds. Starting the recording of the
computer voice 7 seconds late lost the same words. So this is the likely cause, but we have not seen it happen
on that computer.

- What is said while SautiNexa gets ready is now kept, in services too, and written as soon as it can.
- The read-aloud test now says when a piece of speech was left out.
- After a result, choosing a text shows that text. Before, the old result stayed and the new text did not
  appear. A warning shows when the text and the spoken language do not match.
- If another SautiNexa is already running, the new one says so in a message in front of the other windows.

## Two languages on the screen (0.12.0)

One tick box shows each verse from the church's Kiswahili Bible and its English Bible, side by side. AI
translates nothing. Checked on 26 December 2026, on Linux:

- In every chapter of three pairs of Bibles, at every text size, both sides showed the same verses and no word
  was lost.
- In Chrome, 189 slides (wide, 4:3 and OBS) had no words cut off. The letters shrank by 10% at most.
- 466 backend tests passed, with real PostgreSQL 16. 18 were not run because the speech models were not there, and
  2 apply to only one kind of online copy. The speech code did not change. 61 of 61 dashboard tests passed.

Not checked: Windows, a real projector, or reading it from the back of a church. The letters are a quarter smaller
than with one language. Church computers that share a church online all need 0.12.0.

## Better Kiswahili (0.13.0)

A Kenyan reader had 24 of 87 Kiswahili words wrong on 0.11.0 and 23 on 0.12.0, mostly near misses such as
"kikua" for "ikikua". SautiNexa now looks at every letter that the speech model thought of, and prefers real
Kiswahili words. It also writes capitals, full stops, commas and question marks in Kiswahili.

| Check, words wrong in every 100 | Before | After |
| --- | --- | --- |
| 102 recordings from KeyStats (Kiswahili speakers), in the finished program | 28.3 | 18.1 |
| 80 recordings from FLEURS (Kiswahili speakers), in a trial with the same method | 18.4 | 12.3 |
| 40 of the KeyStats recordings with much echo and noise added, trial | 58.8 | 48.0 |
| Our Kiswahili text by a computer voice, 87 words | 28 of 87 | 21 of 87 |

Sentences that are also in the text behind the word list were left out of the first row. The settings were
chosen on 60 other recordings. These are people reading aloud, not preaching.

| Check | Before | After |
| --- | --- | --- |
| Passages in 58 sentences by a computer voice, one from each book where possible | 29 found, 12 wrong suggestions | 38 found, 4 wrong suggestions |
| Full stops inside a text (82 FLEURS texts, without sound) | None written | 68% of those written are right, 56% are found |
| Commas, the same texts | None written | 67% right, 40% found |
| Capitals for names, the same texts | None written | 94% right, 42% found |

- The 4 that are still wrong, like every passage, wait for a person to approve them.
- A stronger model trained on Kenyan speech (mutaician/east-africa-omniasr-300m, Apache 2.0) was tried. With the
  word list it was 18.2 instead of 18.4 on clear speech, and 41 instead of 48 with much echo and noise. It is a new 365 MB
  download, so we wait for results from a real church before changing.
- Grammar is not corrected, because the record must show what was said.
- **Not tried:** the new parts could not run in Wine (the same processor error as before), only load. If they do not
  load on a computer, Kiswahili works as in 0.12.0.

## Auto-correct and capitals (0.14.0)

On a real Windows computer, 0.13.0 wrote 16 of 87 Kiswahili words wrong (built-in microphone, one
reader); 0.12.0 wrote 23 wrong. Some of those 16 were not words at all, such as "arthini".

- **Auto-correct.** A word that is not in the list, and is not built like a Kiswahili verb, is
  replaced by a real word that differs by one sound that is easily mistaken (th and dh, r and l, a
  dropped h). Words that are like no real word stay, because they may be names. On 182 recordings
  of other speakers it changed 27 words: 13 became right, 4 had been right, and 10 were wrong both
  before and after. Wrong words went from 19.9 to 19.5 per 100 (KeyStats) and 12.4 to 12.0 (FLEURS), in a
  trial outside the program. So it removes odd words, but hardly changes the total. None of 51 Kenyan names was changed.
- **Capitals.** Ordinary words such as "kanisa", "asante" and "nenda" had a capital in the middle of
  a sentence, because the counted texts use them in titles and quotations. That is corrected.
- **Pauses.** Every pause ended the sentence. Now, when the next Kiswahili line starts within two
  seconds, SautiNexa looks at both lines, and can take away the full stop and the capital. In the
  reading text it kept 10 of 11 real sentence ends, and joined 27 of 30 pauses inside sentences. The
  limit was chosen on that same text and a page of our own sentences, so expect less in a real
  sermon. A line that a person corrected is not touched. English lines are not joined.
- **Check accuracy** compared words in small letters and showed only those. It now also shows the
  text with its capitals and punctuation.

## Test results

On Linux with Python 3.13, Node.js 22 and Chrome, on a computer with four processor cores. The voices were
**computer voices in a silent room**, so these numbers say nothing about a real preacher in a church.

| Check | Result |
| --- | --- |
| Reading English aloud on that Windows computer, built-in microphone, 127 words | 4 wrong with "English only" (words usually after 5.2 seconds), 19 wrong with Automatic, 14 of them the lost opening. One reader, once each |
| Backend tests, with real PostgreSQL 16 and the real speech models | 474 passed, 2 not run because they apply to only one kind of online copy |
| Dashboard tests | 60 of 60 passed |
| Reading English aloud, 127 words | 0 wrong |
| Reading Kiswahili aloud, 87 words | 27 and 29 wrong in two runs. This voice is Congolese, and the text is our own |
| Reading ten passages aloud | 8 found and 1 wrong before the correction above, 10 found and 0 wrong after it. It is the same recording that showed the mistake, so this is no independent proof |
| Words and passages ready after a piece of speech | Usually 1.3 to 1.8 seconds, the slowest 4.1 seconds, with the pause that ends it |
| Memory, without the browser | At most 1.9 GB |
| Processor, without the browser | 14% on average in a service of one minute |
| Ten minutes of speech without a break | Memory stopped growing after about seven minutes |
| Known security problems in the libraries (pip-audit and npm audit) | One, in Pillow (CVE-2026-137940), without a corrected version yet. SautiNexa does not use the part that has it |

The installer was tried in Wine, which imitates Windows:

| Check | Result |
| --- | --- |
| Installing, the shortcuts, and the first start | Worked. The dashboard was ready after 14 seconds |
| Records from version 0.10.0 | Copied, and the old folder was left as it was |
| Speech recognition | **Could not be tried.** The speech library stopped with an error that comes from Wine and the processor of the test computer. The same library already works in 0.10.0 on Windows |

For that test, one library (NumPy) was replaced by an older version, because Wine lacks a function that the new
one uses. Version 0.11.0 was then installed on one real Windows 11 computer, and its records were kept.

## Known limitations

- The installer is not signed, so Windows warns. A certificate costs money every year. On some new
  computers, Smart App Control blocks unsigned programs completely.
- Nothing has been measured in a real church, with a Kenyan speaker, a real projector or a mixer.
- Correcting a line does not look for passages in it again.
- The three texts are short. Different people should read them, in the real room.
- The Kiswahili text needs to be read by a Kiswahili speaker, and corrected if it sounds unnatural.
- This was our own testing, not an independent security assessment.

## Next task

Install it on the church computer, read the texts aloud, and use it in one service. The numbers decide what
to improve first.
