# SautiNexa

**An offline sermon assistant for churches that preach in Kiswahili and English.** It listens to the preacher, finds the Bible verse, and lets a person approve it before the church sees it.

Made in Kenya for the VisionTech Hackathon, December 2026, by [your name].

| About | Where |
| --- | --- |
| Demo video | [link] |
| Pitch deck | [link] |
| Version | 0.14.0, for Windows 10 and 11 |
| Install and use it | [docs/user-guide.md](docs/user-guide.md) |

![The operator's screen, with the live transcript on the left, a detected verse waiting for approval on the right, and the projector preview below](docs/images/operator-screen.png)

*The operator's screen in version 0.5.0, tested with computer voices. Newer versions add more buttons.*

## Contents

1. [The problem](#the-problem)
2. [The solution](#the-solution)
3. [How it works, step by step](#how-it-works-step-by-step)
4. [How the agents work together](#how-the-agents-work-together)
5. [Architecture](#architecture)
6. [What we measured](#what-we-measured)
7. [Safety and privacy](#safety-and-privacy)
8. [Run it](#run-it)
9. [How it was built with AI](#how-it-was-built-with-ai)
10. [Limits and next steps](#limits-and-next-steps)
11. [Credits and licences](#credits-and-licences)

## The problem

When a preacher names a verse, a volunteer has to find it and project it before the moment passes. Three things make this harder:

- **Two languages.** The preacher moves between Kiswahili and English, often in the same service. We read the public pages of similar products and found none that says it understands spoken Kiswahili.
- **Unreliable internet.** Some of those products need a connection to listen, or listen offline only on newer Macs.
- **No record.** After the service, there is often no written record of what was preached.

## The solution

SautiNexa runs on an ordinary Windows laptop beside the projector. After the first setup, listening, finding verses and projecting need no internet.

| It does this | How |
| --- | --- |
| Writes the sermon as text | Speech models on the laptop, one for English and one for Kiswahili |
| Tells the languages apart | Marks each line EN or SW, and starts a new line when the language changes |
| Finds scripture | Understands spoken references such as "Warumi nane, ishirini na nane", and quotations without a reference |
| Shows the exact verse | Text comes from five Bibles stored on the laptop. AI never writes a verse |
| Waits for a person | The operator approves, edits or rejects each verse |
| Projects it | On a second screen or in OBS, in Kiswahili, in English, or both side by side |
| Keeps a record | Key points, topics and verses, with search, and Word and PDF files |

A phone on the same Wi-Fi can be the remote control, with no app to install.

![Romans 8:28 in Kiswahili on the left and English on the right](docs/images/two-languages.png)

*The same verse from a Kiswahili Bible and an English Bible. Nothing here is translated by AI.*

## How it works, step by step

```text
  Preacher speaks
        |
        v
  1. CAPTURE      The browser takes sound from the microphone or mixer
        v
  2. DIVIDE       Speech is found, and cut where the speaker pauses
        v
  3. WRITE        Sound becomes text, in Kiswahili or English
        v
  4. FIND         Rules look for references. Quotations are compared with real Bible text
        v
  5. VERIFY       Does the book, chapter and verse exist? If not, it is never offered
        v
  6. APPROVE      A PERSON approves, edits or rejects        <-- nothing passes without this
        v
  7. PROJECT      The projector and OBS show the slide. A phone can control it
        v
  8. REMEMBER     Sermon record, search, Word and PDF
```

**An example.** The preacher says "Warumi nane, ishirini na nane".

1. The Kiswahili model writes the words, and the line is marked SW.
2. The rules read "Warumi" as Romans, "nane" as 8 and "ishirini na nane" as 28.
3. SautiNexa checks that Romans 8:28 exists, and takes its text from the Kiswahili Bible.
4. The verse appears in the operator's list. If SautiNexa had to guess, it says **Check this one**.
5. The operator presses **Approve**, then **Project**.

## How the agents work together

We designed SautiNexa as a team of eight agents. Each one has a single job, and hands its result to the next.

**These are parts of one program, not eight chatbots.** They use small speech models, fixed rules and arithmetic. SautiNexa has no large language model and no agent framework. We chose this so that it works offline, gives the same answer every time, and cannot invent a verse.

| Agent | Its job | It hands over | Uses AI? | Code in `backend/app/` |
| --- | --- | --- | --- | --- |
| **Audio** | Finds speech and cuts it at pauses | Pieces of speech | Small speech detector | `speech/engine.py` |
| **Language** | Decides whether words are Kiswahili or English | A language and a confidence for each line | No, letter patterns | `speech/language.py` |
| **Transcription** | Writes the words, and Kiswahili punctuation | Lines of text | Speech and punctuation models | `speech/engine.py`, `spelling.py`, `writing.py` |
| **Scripture** | Finds references and quotations | One or more possible passages | No, rules and word matching | `scripture/finder.py`, `parser.py`, `quotes.py` |
| **Verification** | Checks that the passage exists, and gets its exact text | A real verse, or nothing | No | `scripture/bible.py` |
| **Presentation** | Makes slides, and controls the screen | Slides | No | `presentation/` |
| **Sermon record** | Suggests topics and picks key sentences | A record, and Word and PDF files | No, word counts | `sermons/` |
| **Feedback** | Keeps corrections, and counts mistakes | Accuracy results | No | `pilot/` |

### How they coordinate

```text
   LISTENING SIDE (automatic)                 SCREEN SIDE (only a person)

   Audio --> Transcription <--> Language
                  |
                  v
              Scripture
                  |
                  v
             Verification
                  |
                  v
         +------------------+   Approve,   +--------------+
         |  Operator's list | -- then ---> | Presentation | --> projector, OBS, phone
         +------------------+   Project    +--------------+
                  |                               |
                  +---------------+---------------+
                                  v
                           Sermon record

   Feedback works beside them. It compares what was said with what was written.
```

- **One coordinator for live listening.** `speech/listening.py` passes each piece of speech along in order. There is no separate AI that manages the others.
- **Nothing is dropped when the laptop is slow.** Sound waits in a queue, and the dashboard says that it is behind.
- **The agents admit doubt.** An unclear passage is marked, and other possible passages are offered beside it.
- **The two sides are separate.** The code that listens has no way to change the slide. An automatic test checks this.
- **Feedback never changes the models.** A correction is saved beside the first words. No church data is used for training.

## Architecture

```text
   Microphone or mixer
          |
          v
   +-------------------+   live connection   +---------------------+      +----------------+
   |  Dashboard        | <-----------------> |  Backend            | <--> |  SQLite file   |
   |  React            |                     |  Python, FastAPI    |      |  on the laptop |
   +-------------------+                     +---------------------+      +----------------+
                                               |        |        |
                                               v        v        v
                                           Projector   OBS    Phone, encrypted,
                                            window            on the same Wi-Fi

   Optional: cloud sync between the church's own computers (Neon PostgreSQL). Off by default.
```

| Part | Technology |
| --- | --- |
| Dashboard | React 19, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy, WebSockets |
| Records | SQLite on the laptop |
| English speech | NVIDIA Parakeet TDT 0.6B v2 |
| Kiswahili speech | Meta Omnilingual ASR 300M, with our word list of 136,000 Kiswahili words |
| Running the models | sherpa-onnx and ONNX Runtime, on the processor. No graphics card is needed |
| Installer | NSIS. It includes Python, so the church installs nothing else |

The reasons for each choice are in [docs/architecture.md](docs/architecture.md).

## What we measured

All of these are people or computer voices reading aloud, not preaching. **SautiNexa has not been used in a real church service yet.**

| Test | Version | Result |
| --- | --- | --- |
| English, the founder reading aloud twice | 0.11.0 | 3 to 5 wrong words in 100 |
| Kiswahili, the founder reading 87 words | 0.13.0 | 16 wrong, about 18 in 100 |
| Kiswahili, 102 recordings of other speakers | 0.13.0 | About 18 wrong words in 100. The same recordings gave about 28 before |
| Bible passages in 58 Kiswahili sentences, computer voice | 0.13.0 | 38 found, 4 wrong suggestions |
| Time until words appeared, English, the founder's laptop | 0.11.0 | About 5 seconds |
| Automatic tests, on Linux | 0.14.0 | 500 backend and 61 dashboard tests passed. 2 were skipped |

The founder's earlier Kiswahili readings had 30 and 24 wrong words on 0.11.0, and 23 on 0.12.0. English is ahead, and Kiswahili is still improving. A church can repeat these tests with its own voices, on the **Check accuracy** page.

## Safety and privacy

- **Nothing reaches the screen without a person.** This is a safety feature that some other products also have.
- **Bible text is never generated.** It comes only from the stored Bibles.
- **Key points are copied, not written.** They are sentences from the transcript, so they never say what the preacher didn't say.
- **Sound is never saved.** Only the words are kept, on the church's own computer.
- **Accounts and roles** for owners, administrators and operators. The phone connection is encrypted.
- **Backups are made every day**, but they are not encrypted, so keep the files safe.

## Run it

**To use it:** open the Windows installer and follow [docs/user-guide.md](docs/user-guide.md). You need 64-bit Windows 10 or 11, 8 GB of memory and about 2.5 GB of free space. The first start downloads about 775 MB of speech models, so it needs internet once.

**To work on the code**, with Python, Node.js and Git installed, open PowerShell in this folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\check.ps1    # checks that your computer has what is needed
.\scripts\setup.ps1    # installs the libraries and speech models
.\scripts\start.ps1    # opens the dashboard at http://127.0.0.1:5173
.\scripts\test.ps1     # runs the tests
```

**No microphone?** Type `Warumi 8:28` in the box under **Detected scripture**, then press **Add**, **Approve** and **Project**.

| Folder | What it holds |
| --- | --- |
| `backend/app/` | The agents and the rest of the backend |
| `backend/tests/` | Backend tests |
| `frontend/src/` | The dashboard and its tests |
| `installer/` | Makes the Windows installer |
| `docs/` | User guide, architecture, Bible licences, and a report for each phase |

## How it was built with AI

SautiNexa was built with Claude, an AI assistant by Anthropic, which wrote most of the code. The founder set the goals and rules, made the product decisions, and tested it on their own laptop. The first code was saved on 22 December 2026.

The building itself was done by a team of AI agents:

- **One Claude coordinator** spoke with the founder and gave out the work.
- **A separate Claude agent for each phase** built and tested its part: foundation, transcription, languages, scripture, projection, sermon records, backup and sync, phone remote, and pilot. Another one helped to prepare this entry.
- **They shared** one code history, short project notes and a report for each phase, and sent each other messages when their work overlapped.
- **The founder tested and decided.** For example, they reported Kiswahili words that do not exist, and versions 0.13.0 and 0.14.0 came from that.

Claude helped to build SautiNexa. It is not inside it, and SautiNexa does not use it while running.

## Limits and next steps

**Today's limits**

- Kiswahili still has too many mistakes to sell the product.
- It has not been tried in a real service, with a church mixer, or with a real projector.
- Version 0.14.0 has passed its automatic tests on Linux. [Remove this line when it works on your laptop.]
- The installer is not signed, so Windows shows a warning.
- The licence keys and M-Pesa payment for paid plans are not built yet.

**Next steps**

1. Make Kiswahili more accurate, and measure it with more Kenyan voices.
2. Use it in one church, then in five pilot churches.
3. Add licence keys and M-Pesa, and start at a proposed KES 1,500 a month.

## Credits and licences

| What | Licence |
| --- | --- |
| Parakeet TDT 0.6B v2, by NVIDIA, converted by the sherpa-onnx project | CC BY 4.0 |
| Omnilingual ASR 300M, by Meta. Changed to write only Latin letters | Apache-2.0 |
| Silero VAD, which finds speech | MIT |
| punct_cap_seg_47_language, by 1-800-BAD-CODE. Made smaller by us | Apache-2.0 |
| FLEURS, by Google. Letter patterns and one short recording | CC BY 4.0 |
| Kiswahili word counts, made by us from the Kiswahili Wikipedia and the Neno Bible | CC BY-SA 4.0 |
| King James, Berean Standard, World English and American Standard Bibles | Public domain. Printing the King James in the United Kingdom needs permission |
| Biblica® Toleo Wazi Neno: Bibilia Takatifu™, © 1984, 1989, 2009, 2015 Biblica, Inc. | CC BY-SA 4.0 |

All Bible texts were downloaded from eBible.org. The software libraries are listed in [docs/architecture.md](docs/architecture.md), and the Bible licences in [docs/bible-versions.md](docs/bible-versions.md).

SautiNexa's own code: © 2026 [your name]. No open-source licence has been chosen, so please ask before you reuse it.
