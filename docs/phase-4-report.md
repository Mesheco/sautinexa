# Phase 4 report: finding scripture

22 December 2026, version 0.4.0

## What is new

- **Spoken references** in English and Kiswahili, such as "Warumi nane, ishirini na nane". Numbers
  that the speech model runs together, such as "Romans 828", are divided and marked for checking.
- **Quotations** without a reference. "Trust in the Lord with all your heart" finds Proverbs 3:5.
- **Five Bibles:** KJV, Berean Standard, World English and American Standard in English, and Neno in
  Kiswahili. `bible-versions.md` explains their licences, and how to get others.
- **A list for the operator** to approve, edit or reject each passage, or type one.
- **Checking.** A chapter or verse that does not exist is never offered, and verse text only ever
  comes from the Bible files.

## How accurate it is

**All spoken tests used computer voices, not people.** The English voice is British and the
Kiswahili voice was made from Congolese speech. Real preachers in a real church will differ.

References, spoken by the computer voices and heard by our own speech models:

| Test | Right passage | Clear, but wrong |
| --- | --- | --- |
| 20 new English sentences, first try | 17 | 0 |
| 20 new Kiswahili sentences, first try | 12 | 0 |
| The same Kiswahili sentences, after we fixed what the first try showed | 16 | 0 |

The last row is not a fair test, because those sentences were used for the fixes. Most misses came
from the speech model, which wrote the name of the book too badly to recognise.

Quotations, from Bible text that we damaged on purpose (about 1 word in 5 missing, wrong or
misspelled), 150 of each:

| Test | Right verse first | Among the other choices | Wrong verse |
| --- | --- | --- | --- |
| Whole verses, KJV | 145 | 2 | 1 |
| Whole verses, Neno | 149 | 1 | 0 |
| 10 words, KJV | 97 | 1 | 2 |
| 10 words, Neno | 138 | 5 | 1 |

The rest were not found. False alarms:

| Ordinary text | False alarms |
| --- | --- |
| 284 news sentences, for references | 0 |
| 24,000 Bible verses in everyday prose, for references | 2 after fixes, both marked for checking. It was 12 before |
| 284 news sentences, for quotations | 0 |
| 45 sentences of church talk that we wrote, for quotations | 3. Each is close to a real verse, such as "his mercy endures forever" |

## Test results

All of this ran on Linux with Python 3.13.18, Node.js 22.24.0 and Chrome. **Version 0.4.0 has not been
run on Windows or with a real microphone.**

| Check | Result |
| --- | --- |
| Backend tests, including the real speech models | 223 of 223 passed |
| Dashboard tests | 23 of 23 passed |
| Python style check, TypeScript check and dashboard build | Passed |
| Put 0.4.0 over 0.2.0 and over 0.3.0, each with a church, a service and a line | All were still there |
| Listened in Chrome to six computer-spoken sentences | All 5 passages were found, and nothing for "let us thank God for our visitors". An earlier run missed the Kiswahili quotation |
| Approved, typed a passage, changed the Bible, and refreshed the page | All were kept, with no browser errors |

## Known limitations

- Kiswahili quotations are often missed when the speech model joins words together.
- Very short quotations, such as "Jesus wept", are not looked for.
- A passage that crosses chapters, such as John 7:53 to 8:11, shows its first verse and a note.
- "Verse 16" alone uses the last book and chapter that were named, and is marked for checking.
- English psalm titles appear as part of verse 1, as in the source text.
- Approved passages are kept but not projected. That is Phase 5.
- The database grows by about 26 MB, because it holds five Bibles.

## Next task

Try it with your own voice, naming passages the way your preacher does. Send any that come out
wrong, with the transcript line. Then Phase 5, the projector window.
