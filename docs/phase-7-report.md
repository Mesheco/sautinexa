# Phase 7 report: backups, speech models and cloud sync

23 December 2026, version 0.8.0

Part 1 is version 0.8.0, with backups and speech models. Part 2 is version 0.9.0, with cloud sync, and is
at the end.

## Part 1: what is new

- **Backups:** automatic each day and before updates, or with a button. They can be saved to a USB
  drive and used on another computer.
- **Restore:** from the page, or with `scripts\restore.ps1` when SautiNexa does not start. What was there
  is backed up first.
- **Speech models:** see, check, download, repair and remove them without PowerShell.

There are no new libraries and no new database tables.

## Part 1: test results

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

## Part 1: known limitations

- A backup is not encrypted.
- A restore replaces everything. It cannot bring back one church or one service.
- The daily backup is made when SautiNexa starts. Work done after that is in the next one, unless you
  press Back up now.
- Backups stay on this computer until somebody copies them elsewhere.

## Part 2: cloud sync (0.9.0)

- One church can be on several computers. Each works without internet, and changes are joined later.
- When two people changed the same words, SautiNexa shows both versions and asks.
- A computer can be disconnected, a code can be replaced, and the online copy can be deleted.
- One new library, pg8000, and three new tables.

## Part 2: test results

On Linux, with PostgreSQL 16 on the same computer in place of Neon. **It has not been tested with Neon
itself, on Windows, or on a slow connection.** Neon could not be reached from where we build.

| Check | Result |
| --- | --- |
| Backend tests, including the real speech models | 367 of 367 passed |
| The sync tests again, with real PostgreSQL | 21 of 21 passed |
| Dashboard tests | 47 of 47 passed |
| A church tried to read, change and add rows of another church | PostgreSQL refused |
| Encrypted connection to a server with a wrong certificate | Refused, and nothing was sent |
| Chrome: put a church online, joined from a second copy, and chose between two titles | Both had the chosen title |
| Internet dropped at the end of a visit | Nothing was lost, and the next visit sent it |
| A year of services: 104 services with 500 lines each | 2.8 seconds to send, 0.8 to compare, 29 MB online |

Those times are without the internet. The first visit to Neon will take longer.

## Part 2: known limitations

- Anyone with a church's code can read and change all its records. There are no user accounts yet.
- The online copy is not encrypted beyond what Neon does. Neon's staff could technically read it.
- A new computer that already has its own services under the same church name cannot join.
- If words are typed at the moment a connection drops, SautiNexa can ask about your own two versions.
- Other open pages show new records only after you press Show them.

## Next task

Try sync with a real Neon database. Then Phase 8: web administration and the Android remote control.
