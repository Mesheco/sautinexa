# Phase 9 report, part 1: installer and pilot

23 December 2026, version 0.11.0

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

## Test results

On Linux with Python 3.13, Node.js 22 and Chrome, on a computer with four processor cores. The voices were
**computer voices in a silent room**, so these numbers say nothing about a real preacher in a church.

| Check | Result |
| --- | --- |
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
one uses. **The installer has not been run on real Windows.**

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
