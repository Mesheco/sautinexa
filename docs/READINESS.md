# Readiness check for the hackathon

Made on 28 December 2026, for version 0.18.0, which adds a Sheng trial to 0.17.0. We checked the program, not the plan.

**In short:** the main path works from a prepared sermon to quiz results, and the demo can be shown without internet.
Kiswahili still makes about 18 mistakes in 100 words. No church or class has used SautiNexa yet.

## Every feature and its label

*Verified* means that automatic tests cover it and the founder has used it on a Windows laptop.

| Feature | Label |
| --- | --- |
| Live transcription in English and Kiswahili | IMPLEMENTED AND VERIFIED, with the mistakes below |
| Language of each line | IMPLEMENTED AND VERIFIED |
| Finding a named passage, and the exact text | IMPLEMENTED AND VERIFIED |
| Approve, edit, reject, and the projector window | IMPLEMENTED AND VERIFIED, on a laptop screen only |
| Phone as a remote control | IMPLEMENTED AND VERIFIED |
| Accounts for owners, administrators and operators | IMPLEMENTED AND VERIFIED |
| Pastor's Desk: own sign-in, sermon editor, private notes, Bible comparison, sending passages | IMPLEMENTED AND VERIFIED, but no pastor has used it |
| Two languages side by side, ten Bibles, a page for OBS | IMPLEMENTED BUT NOT FULLY VERIFIED |
| Sermon record, search, Word and PDF files | IMPLEMENTED AND VERIFIED |
| Lesson, quiz before and after, results | IMPLEMENTED AND VERIFIED, but no class has used it |
| Windows installer | 0.17.0 IMPLEMENTED AND VERIFIED on the founder's laptop. 0.18.0 IMPLEMENTED BUT NOT FULLY VERIFIED |
| Backups | PARTIALLY IMPLEMENTED: they work, but are not encrypted |
| Cloud sync | PARTIALLY IMPLEMENTED: one computer has sent records, two were never tried |
| Roles | PARTIALLY IMPLEMENTED: five levels, no single permissions |
| Sharing, comments and older versions on the Pastor's Desk | PLANNED |
| Ask SautiNexa, Congregation Connect, learners on their own phones | PLANNED |
| Sheng: a trial with a list of common words | PARTIALLY IMPLEMENTED: 17 of 23 Sheng words right with a computer voice, no real speaker yet |
| Payments, licence keys | NOT IMPLEMENTED |
| Kiswahili accuracy | REQUIRES ATTENTION: about 18 wrong words in 100 |

## The eight questions

1. **What works?** The whole path: prepare, listen, find, approve, project, keep, teach and measure.
2. **What works in part?** Backups, cloud sync and roles, as the table says.
3. **What is not there?** Everything marked PLANNED or NOT IMPLEMENTED.
4. **What is broken?** We know of no broken function. Kiswahili mistakes are the largest weakness.
5. **What must be done before submission?** Record
   the video. Fill in the name and links in the README. Decide how the judges get the code.
6. **What waits until after?** Encrypted backups, single permissions, the second part of the Pastor's Desk, licences
   for more Bibles, and Kiswahili tests with more voices.
7. **Does it meet the competition's functional needs?** We think so: it is a working program for teaching and learning,
   with code, tests and documents. The judges decide.
8. **Can the demo be shown reliably?** It ran from start to end in our Linux tests. The founder also went through
   it on their Windows laptop with 0.17.0. If the microphone fails, type `Warumi 8:28` in the box under Detected scripture.

## Tests

| Test | Result |
| --- | --- |
| Backend, on Linux | 574 passed, 2 skipped, because they need a PostgreSQL server |
| Dashboard, on Linux | 72 passed |
| Pastor's Desk in a real browser: sign in, write, reload, search, send, approve, project | Passed |
| Can the owner, an administrator, another pastor or an operator open a pastor's sermon? | No, all were refused |
| Backend on real Windows | 551 of 554 passed with 0.15.0. The 3 causes were corrected in 0.15.1, but not run there again |
| Church service, class, real projector, OBS | Never tried |

## The code folder

| Check | Result |
| --- | --- |
| Passwords, keys and connection strings in the code or its history | None found. Those in the tests are made up |
| Church records, sound recordings of the founder, or private addresses | None found |
| Third-party licences | Listed in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) |
| Bible licences | Listed in [bible-versions.md](bible-versions.md). No NIV |
| Screenshots | 14 real screens in `docs/screenshots/`, with a made-up church and people |
| Licence for SautiNexa's own code | Not chosen. All rights stay with the founder until then |
| Name and links in the README | Still to fill in |

## The 17 deliverables

| Deliverable | State |
| --- | --- |
| 1. Verified audit | Complete: this page |
| 2. Stable first product | Partly: 0.17.0 works on the founder's Windows laptop, 0.18.0 is not confirmed there yet |
| 3. Branding | Complete |
| 4. Interface | Complete for the demo. Menus are in English only |
| 5. README | Partly: name and links are missing |
| 6. THIRD_PARTY_NOTICES.md | Complete |
| 7. Bible licence record | Complete. A lawyer should read it before sales |
| 8. Screenshots | Complete |
| 9. Devpost description | Partly: drafted, and waits for the founder's own story |
| 10. Repository readiness | Complete: the table above |
| 11. Video script | Complete. The video is not recorded yet |
| 12. Pitch deck | Partly: drafted, and waits for the founder's name and approval |
| 13. Commercial model | Partly: drafted. No customer has seen the prices |
| 14. Competitive position | Complete, from public pages only |
| 15. Roadmap | Complete |
| 16. Final test report | Partly: Linux complete, Windows missing |
| 17. Submission checklist | Partly: the last steps are the founder's |
