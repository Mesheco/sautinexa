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
