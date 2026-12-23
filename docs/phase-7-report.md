# Phase 7 report, part 1: backups and speech models

23 December 2026, version 0.8.0

Phase 7 has five parts. The offline database has been there since Phase 1. This version adds backup and
recovery, and model management. **Cloud synchronisation and conflict resolution are not built yet.**
They wait for a decision about where the online copy is kept.

## What is new

- **Backups:** automatic each day and before updates, or with a button. They can be saved to a USB
  drive and used on another computer.
- **Restore:** from the page, or with `scripts\restore.ps1` when SautiNexa does not start. What was there
  is backed up first.
- **Speech models:** see, check, download, repair and remove them without PowerShell.

There are no new libraries and no new database tables.

## Test results

All of this ran on Linux with Python 3.13, Node.js 22, PowerShell 7.6 and Chrome. **Version 0.8.0 has
not been run on Windows.**

| Check | Result |
| --- | --- |
| Backend tests, including the real speech models | 330 of 330 passed |
| Dashboard tests | 43 of 43 passed |
| Python style check, TypeScript check and dashboard build | Passed |
| Updated a 0.7.0 copy with one service and one approved verse | It made a backup, and the records stayed |
| Chrome: saved a copy, added a wrong service, brought the copy back | The wrong service was gone and the verse was there, in 1.9 seconds |
| Destroyed the data file, then ran start and restore | Start stopped and said what to do. Restore brought the records back |
| Damaged the Kiswahili model, pressed Check, then Download | The damage was found and repaired |
| Changed, cut or unknown backup files | Refused, and the records stayed |

Not tested: a real power cut during a restore, and a database as large as a year of services.

## Known limitations

- A backup is not encrypted.
- A restore replaces everything. It cannot bring back one church or one service.
- The daily backup is made when SautiNexa starts. Work done after that is in the next one, unless you
  press Back up now.
- Backups stay on this computer until somebody copies them elsewhere.

## Next task

Cloud synchronisation: one church's records on two computers, with changes made offline sent later, and
a choice for a person when both changed the same thing.
