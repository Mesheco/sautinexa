# Phase 6 report: sermon records

23 December 2026, version 0.6.0

## What is new

- **A sermon record for each service:** title, preacher, topics, key points and summary. It saves
  itself while you type.
- **Suggested topics and key points** in English and Kiswahili, without internet.
- **The scripture of the sermon,** collected from what you approved or projected, with its exact text.
- **Find a sermon:** search all services of a church by word, topic, preacher or passage.
- **Word and PDF files** of the whole record, with or without the transcript.

## Summaries: what SautiNexa does and does not do

Key points are sentences that the preacher said, chosen by arithmetic. SautiNexa looks for the
sentences that use the words the sermon keeps returning to. It leaves out quoted scripture. Each
point is marked "Word for word from the transcript" or "Written by hand", and the saved file shows
the difference too.

It does not write a summary in new words. That needs an AI language model, which is a large download,
needs a strong computer, and can state things that the preacher never said. We could not test one
here. If you want it, it can be added as an extra choice, clearly marked as written by AI.

## Test results

All of this ran on Linux with Python 3.13.18, Node.js 22.24.0, PowerShell 7.6 and Chrome. **Version
0.6.0 has not been run on Windows, and the Word file has not been opened in Microsoft Word.** We
opened it in LibreOffice.

| Check | Result |
| --- | --- |
| Backend tests, including the real speech models | 294 of 294 passed |
| Dashboard tests | 37 of 37 passed |
| Python style check, TypeScript check and dashboard build | Passed |
| Made a record in Chrome, and saved it as Word and PDF | Both files opened and had the same words |
| Typed, and left the page at once | The last words were saved |
| Updated a 0.5.0 copy with an approved passage, using the steps in the README | The passage was in the new record |
| Started 0.6.0 without running setup first | It stops, and says to run setup |
| Searched 260 made-up services with 500 lines each | 0.9 to 1.4 seconds |
| First press of Suggest after starting | 3.4 seconds |

**How good the suggestions are has not been measured.** We tried two short sermons that we wrote
ourselves, one in each language. The key points were on the subject. The first version chose a notice
about switching off phones, so we changed the rule. A real sermon, with mistakes in the transcript,
will give weaker results.

## Changed in 0.6.1

On 23 December, lyn reported that the Suggest button did not respond. It was grey without a
transcript, and a short transcript gave only a faint message. Now it can always be pressed and
says clearly what happened. Two full sentences are enough for one key point.

## Changed in 0.7.0: fewer wrong English words

**The problem.** On 23 December lyn read a prepared text aloud on their PC. Much of the transcript
was wrong: "when the harvest is late" became "when the others are dead", and "mends the fence" became
"wins the fence".

**The fix.** A new English speech model, NVIDIA Parakeet, replaces Whisper base. Quiet sound is also
made louder before the model hears it. Wrong words per 100, in Automatic, on 14 FLEURS recordings:

| Sound | 0.6.1 | 0.7.0 |
| --- | --- | --- |
| Clear | 12 | 7 |
| With a strong echo and noise added | 44 | 14 |
| Very quiet | 16 | 7 |
| Kiswahili, 10 recordings (its model did not change) | 24 | 24 |

In the first comparison, with 25 recordings, Whisper small made 21 mistakes per 100 in the echo and
was four times slower than Parakeet. All 12 Bible references spoken by a computer voice were found,
before and after. Speed in Automatic did not change.

**What this does not show.** We have no recording of lyn's voice or of Kenyan-accented English, and
the echo was added by a computer. As a hard test, a Kiswahili computer voice read English. In
Automatic, more than 70 words per 100 were still wrong, against more than 80 before. A strong accent
can still cause many mistakes. With "English only", Kiswahili was sometimes still written as English:
10 of 30 pieces, against 9 before.

## Known limitations

- Topics come from a table of 28 subjects, found by counting words. A Kiswahili speaker should check
  the Kiswahili words in `backend/app/sermons/topics.py`.
- A transcript line can be deleted, but its words cannot be corrected yet. Mistakes in the transcript
  also appear in the files.
- Search needs all the words in the same line. It does not find words with a similar meaning.
- Dates in the files use the time zone of the computer.
- Anyone who uses this computer can read every record, because there is no sign-in yet.

## Next task

Try a record on your computer, and open the Word file. Then Phase 7: backup and recovery, managing
the speech models, and synchronising with the cloud.
