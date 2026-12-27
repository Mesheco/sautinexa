# SautiNexa

**SautiNexa listens to a sermon in Kiswahili or English, finds the Bible verse that the preacher names, and shows it on the church screen after a person approves it.** It runs on an ordinary Windows laptop. After the first setup, listening and projecting need no internet.

**After the service, the same sermon becomes a lesson.** A teacher approves it, and learners do a short quiz before and after, in Kiswahili or English, without internet.

*Example: the preacher says "Warumi nane, ishirini na nane". SautiNexa finds Romans 8:28 and offers it to the volunteer at the computer. The volunteer presses Approve, then Project, and the church reads the verse.*

## The problem and the solution

Today, when a preacher names a verse, a volunteer has to search for it by hand and project it before the moment passes.

| The problem in church | What SautiNexa does |
| --- | --- |
| **Too slow.** The preacher moves on while the volunteer is still typing | It listens and offers the verse, ready to approve |
| **Two languages.** Preachers move between Kiswahili and English. We read the public pages of similar products and found none that says it understands spoken Kiswahili | It hears both languages, and can show the verse in Kiswahili, in English, or side by side |
| **Unreliable internet.** Some of those products need a connection to listen | Listening, finding verses and projecting work offline on the laptop |
| **Wrong verses.** A mistake on the screen is seen by the whole church | It offers only verses that exist, takes the words from a stored Bible, and waits for a person to approve |
| **Nothing is kept.** After the service, there is often no written record | It keeps the verses, topics and key points, with search, and Word and PDF files |
| **The teaching ends on Sunday.** Nobody knows what people remember | It turns the sermon into a lesson with a quiz, and compares the answers before and after |

**Who it is for:** churches that preach in both languages, have a projector and a Windows laptop, and rely on volunteers.

## The working flow

![Six steps: the preacher speaks, SautiNexa writes the words, finds and checks the verse, a person approves it, the church sees it, and SautiNexa keeps a record](docs/images/working-flow.png)

## The prototype, step by step

This is a working program, not a design. The pictures of steps 1 to 6 are real screens from version 0.14.0, and those of step 7 are from 0.15.0. For the first ones, computer voices spoke a short sermon. With real speakers, Kiswahili still has more mistakes than English, as [What we measured](#what-we-measured) shows.

### Steps 1 and 2. Speak and listen

The volunteer chooses the microphone and presses **Start listening**. The preacher speaks as usual. Words appear after each pause, and each line is marked **EN** for English or **SW** for Kiswahili.

<img src="docs/images/step-1-listen.png" width="420" alt="The live transcript, with lines marked EN and SW">

### Step 3. Find and check the verse

When the preacher names or quotes a passage, it appears under **Detected scripture** with its exact text. If SautiNexa had to guess, it says **Check this one**. Here it was not sure about Mathayo 5:3, so it asks the volunteer to compare.

<img src="docs/images/step-2-find.png" width="420" alt="Three passages waiting for the volunteer. Mathayo 5:3 has a gold border and says Check this one">

### Step 4. A person approves

The volunteer presses **Approve**, **Edit** or **Reject**. Nothing goes to the projector by itself.

<img src="docs/images/step-3-approve.png" width="420" alt="Two approved passages, each with a Project button">

### Step 5. Show it to the church

The volunteer presses **Project**. The verse appears on the projector, and in a live stream if the church uses OBS, a free streaming program. A phone on the same Wi-Fi can change the slides. Here one tick box shows both languages, each from a real Bible.

![John 3:16 in Kiswahili on the left and English on the right](docs/images/step-4-project.png)

### Step 6. Keep the sermon record

After the service, SautiNexa suggests topics and key points from the transcript. The church can change them, search old sermons, and save a Word or PDF file. This test sermon was too short for topics, so only key points were suggested.

![The sermon record page](docs/images/step-5-record.png)

### Step 7. Turn the sermon into a lesson

Press **Lesson and quiz**, then **Make a lesson**. SautiNexa copies the title, key points and approved verses. The teacher adds objectives, activities and questions to talk about, presses **Suggest questions**, and approves everything. Learners see nothing before that.

![A lesson draft on the left. On the right, quiz questions with the right answer marked](docs/images/step-7-lesson.png)

Each learner does the quiz before the lesson, and again after it, on the same laptop. They write a nickname, never a full name, and can change between Kiswahili and English at any moment.

<img src="docs/images/step-8-quiz.png" width="560" alt="A quiz question in Kiswahili: which word is missing from John 3:16">

The teacher then sees what changed, for each learner and each question. *The two learners in this picture are made up, and a script pressed their answers. No real class has used it yet.*

![Learning results: right answers before and after the lesson](docs/images/step-9-results.png)

### Try it yourself in one minute

You need no microphone and no projector. Start SautiNexa, type `Warumi 8:28` in the box under **Detected scripture**, then press **Add**, **Approve** and **Project**. The small picture in the **Projector** panel shows what the church would see.

## More about the project

| About | Details |
| --- | --- |
| Made by | [your name], in Kenya, for the VisionTech Hackathon, December 2026 |
| Demo video | [link] |
| Pitch deck | [link] |
| Install and use it | [docs/user-guide.md](docs/user-guide.md) |

- [How the parts work together](#how-the-parts-work-together)
- [How the quiz is made](#how-the-quiz-is-made)
- [Architecture](#architecture)
- [What we measured](#what-we-measured)
- [Safety and privacy](#safety-and-privacy)
- [Run it](#run-it)
- [How it was built with AI](#how-it-was-built-with-ai)
- [Limits and next steps](#limits-and-next-steps)
- [Credits and licences](#credits-and-licences)

## How the parts work together

SautiNexa has nine parts. Each one has a single job, and hands its result to the next.

**These are ordinary parts of one program, not AI agents or chatbots.** They use small speech models, fixed rules and arithmetic. SautiNexa has no large language model and no agent framework. We chose this so that it works offline and cannot invent a verse.

| Part | Its job | It hands over | Uses AI? | Code in `backend/app/` |
| --- | --- | --- | --- | --- |
| **Audio** | Finds speech and cuts it at pauses | Pieces of speech | Small speech detector | `speech/engine.py` |
| **Language** | Decides whether words are Kiswahili or English | A language and a confidence for each line | No, letter patterns | `speech/language.py` |
| **Transcription** | Writes the words, and Kiswahili punctuation | Lines of text | Speech and punctuation models | `speech/engine.py`, `spelling.py`, `writing.py` |
| **Scripture** | Finds references and quotations | One or more possible passages | No, rules and word matching | `scripture/finder.py`, `parser.py`, `quotes.py` |
| **Verification** | Checks that the passage exists, and gets its exact text | A real verse, or nothing | No | `scripture/bible.py` |
| **Presentation** | Makes slides, and controls the screen | Slides | No | `presentation/` |
| **Sermon record** | Suggests topics and picks key sentences | A record, and Word and PDF files | No, word counts | `sermons/` |
| **Feedback** | Keeps corrections, and counts mistakes | Accuracy results | No | `pilot/` |
| **Learning** | Makes a lesson and quiz questions, and counts the answers | A quiz, and results before and after | No, fixed rules | `learning/` |

### How they coordinate

![Audio, Transcription, Language, Scripture and Verification pass work to a person, who approves it for Presentation and the Sermon record. Feedback works beside them](docs/images/parts.png)

Learning is not in the picture. It starts after the service, from the sermon record, and cannot change the slide.

- **One coordinator for live listening.** `speech/listening.py` passes each piece of speech along in order. There is no separate AI that manages the others.
- **Nothing is dropped when the laptop is slow.** Sound waits in a queue, and the dashboard says that it is behind.
- **The parts admit doubt.** An unclear passage is marked, and other possible passages are offered beside it.
- **The two sides are separate.** The code that listens has no way to change the slide. An automatic test checks this.
- **Feedback never changes the models.** A correction is saved beside the first words. No church data is used for training.

## How the quiz is made

| Question | How it is made |
| --- | --- |
| **Which word is missing?** | One word is taken out of an approved verse. The wrong answers come from a fixed list of plain words |
| **Where is this verse?** | The verse is shown, with its own reference and three others from the same book |
| **True or false** | The verse is shown with its own reference, or with another real one |
| **The teacher's own** | Written by the teacher, in one language |

- **No text is generated.** The first three use verses from the stored Bibles, in both languages. SautiNexa checks each verse and its answer again when the teacher approves.
- **The first quiz shows no answers**, because they would spoil the second one.
- **It measures memory of the same questions.** That is not proof of deep understanding, so the teacher adds questions about meaning.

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
| Automatic tests, on Linux | 0.15.0 | 554 backend and 66 dashboard tests passed. 2 were skipped |

The founder's earlier Kiswahili readings had 30 and 24 wrong words on 0.11.0, and 23 on 0.12.0. English is ahead, and Kiswahili is still improving. A church can repeat these tests with its own voices, on the **Check accuracy** page.

## Safety and privacy

- **Nothing reaches the screen without a person.** This is a safety feature that some other products also have.
- **Bible text is never generated.** It comes only from the stored Bibles.
- **Key points are copied, not written.** They are sentences from the transcript, so they never say what the preacher didn't say.
- **Sound is never saved.** Only the words are kept, on the church's own computer.
- **Learners are known by nicknames only.** Their results stay on the laptop and in its backups, are never synced, and can be deleted. Before children use it, ask a parent or guardian.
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

| Folder | What it holds |
| --- | --- |
| `backend/app/` | The parts above and the rest of the backend |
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
- No class has used the lessons and quiz. Learners take turns on one laptop, and each service has one lesson.
- Version 0.15.0 has passed its automatic tests on Linux. [Remove this line when it works on your laptop.]
- The installer is not signed, so Windows shows a warning.
- The licence keys and M-Pesa payment for paid plans are not built yet.

**Next steps**

1. Make Kiswahili more accurate, and measure it with more Kenyan voices.
2. Use it in one church and one class, then in five pilot churches.
3. Let learners answer on their own phones, over the same Wi-Fi.
4. Add licence keys and M-Pesa, and start at a proposed KES 1,500 a month.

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
