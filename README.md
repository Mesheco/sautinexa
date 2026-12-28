<p align="center">
  <img src="branding/sautinexa-logo.png" width="620" alt="SautiNexa. Where the Word Meets Intelligence.">
</p>

# SautiNexa

### The Intelligent Church Communication, Sermon Research and Learning Platform

> **Where the Word Meets Intelligence.**

**SautiNexa listens to a sermon in Kiswahili or English, finds the Bible verse that the preacher names, and presents it on the church screen after a person approves it.** After the service, the same sermon becomes a searchable record, and then a lesson with a quiz.

*Example: the preacher says "Warumi nane, ishirini na nane". SautiNexa finds Romans 8:28 and offers it to the volunteer at the computer. The volunteer presses Approve, then Project, and the church reads the verse.*

| | |
| --- | --- |
| **Version** | 0.18.0, December 2026 |
| **Status** | A working prototype. It has not been used in a real church service or class yet |
| **Runs on** | 64-bit Windows 10 or 11, 8 GB of memory, no graphics card |
| **Internet** | Needed once, for the first setup. After that, listening, presenting, records and lessons work offline |
| **Languages** | English and Kiswahili. Sheng as a first trial |
| **Made with** | Python, FastAPI, SQLite, React, TypeScript, and speech models that run on the laptop |

**Download:** [Windows installer, version 0.18.0](https://drive.google.com/file/d/1RivjeCHUiTaX7atjbURU56QmbAi7l_yJ/view?usp=sharing) · [Source code as a zip](https://drive.google.com/file/d/1vJdNxle8Jj8fiPwqVbKuGKvuJHWUKDLv/view?usp=sharing) · [This README as a PDF](https://drive.google.com/file/d/1LyKEJAtT2EzxjE6S4cMaOvBl_xJFUQA0/view?usp=sharing)

*Unzip the installer and open it. Windows may warn you, because the program is not signed yet: choose **More info**, then **Run anyway**. The first setup needs internet.*

**Our mission:** a church should not lose the knowledge, teaching and learning value of a sermon when the service ends.

**Contents:** [Problem and solution](#the-problem-and-the-solution) · [Five areas](#one-sermon-five-connected-areas) · [Step by step](#what-works-today-step-by-step) · [Why SautiNexa?](#why-sautinexa) · [What is planned](#what-is-planned) · [The parts](#how-the-parts-work-together) · [Architecture](#architecture) · [Measurements](#what-we-measured) · [Privacy](#safety-and-privacy) · [Install](#run-it) · [Roadmap](#roadmap-and-pilot) · [Licences](#credits-and-licences)

## The problem and the solution

> Every week, churches generate valuable biblical teachings through sermons, worship and Bible study, yet much of this knowledge remains undocumented, difficult to retrieve and underutilised for future teaching and learning. Language barriers, limited digital tools and fragmented church workflows make it even harder to preserve and share this knowledge. SautiNexa addresses this challenge by transforming spoken sermons into searchable, verified and reusable knowledge—connecting sermon preparation, live communication, Scripture retrieval, preservation and Christian learning through one intelligent, offline-first platform.

**Our promise:** Helping churches listen, understand, verify, preserve and teach the Word through responsible artificial intelligence.

In daily church work, it looks like this. Today, when a preacher names a verse, a volunteer has to search for it by hand and project it before the moment passes. When the service ends, most of the teaching is lost.

| The problem in church | What SautiNexa does today |
| --- | --- |
| **Too slow.** The preacher moves on while the volunteer is still typing | It listens and offers the verse, ready to approve and present |
| **Two languages.** Preachers move between Kiswahili and English, often in the same sermon | It hears both languages, and can present the verse in Kiswahili, in English, or side by side |
| **Unreliable internet.** A lost connection should not stop a service | Listening, finding verses and presenting work offline on the laptop |
| **Wrong verses.** A mistake on the screen is seen by the whole church | It offers only verses that exist, takes the words from a stored Bible, and waits for a person to approve |
| **Nothing is kept.** After the service, there is often no written record | It keeps the transcript, verses, topics and key points, with search, and Word and PDF files |
| **The teaching ends on Sunday.** Nobody knows what people remember | It turns the sermon into a lesson with a quiz, and compares the answers before and after |

**Who it is for:** churches that preach in both languages, have a projector and a Windows laptop, and rely on volunteers.

## One sermon, five connected areas

SautiNexa follows one sermon from preparation to learning. All five areas have working parts today. The table shows what is still missing.

```mermaid
flowchart LR
    A["1. Prepare<br/>Pastor's Desk"] --> B["2. Listen<br/>Live service"]
    B --> C["3. Verify and present<br/>A person approves,<br/>the church sees it"]
    C --> D["4. Preserve<br/>Sermon record"]
    D --> E["5. Teach<br/>Lesson and quiz"]
    D -.-> F["Ask SautiNexa<br/>(planned)"]
```

We use four labels in this document, so that a plan never looks like a feature:

| Label | Meaning |
| --- | --- |
| 🟢 **Tested** | Our automatic tests cover it, and the founder has used it on a Windows laptop |
| 🔵 **Built** | It works in our own tests on Linux, but nobody has confirmed it in real use |
| 🟡 **Partly built** | Some of it works, and the rest is missing |
| ⚪ **Planned** | There is no code yet |

No independent person has checked any feature yet.

| Area | What it does | Status |
| --- | --- | --- |
| **1. Pastor's Desk** | Its own sign-in and a pastor's role. Sermon editor, Bibles side by side, private notes, Word file, and the chosen passages sent to the live service | 🟢 Tested, but no pastor has used it |
| | Sharing, comments, series, calendar, older versions and cross-references | ⚪ Planned |
| **2. Live service** | Writes the words, in English and Kiswahili, and marks the language of each line | 🟢 Tested |
| | Sheng, the street language of Nairobi: keeps about 60 common words and shows their meaning | 🟡 First trial. Tested only with a computer voice |
| **3. Scripture and presentation** | Finds references and quotations, offers other possible passages, and waits for approval | 🟢 Tested |
| | Presents on the projector window, with the phone as a remote | 🟢 Tested, but not with a real projector |
| | Kiswahili and English side by side, and a page for OBS | 🔵 Built |
| | Ten stored Bibles, nine in English and one in Kiswahili. The church chooses one for each language, and searches it by reference or by word | 🔵 Built |
| **4. Church knowledge** | Sermon record, topics, key points, Word and PDF files, search with times | 🟢 Tested |
| | Ask SautiNexa, which answers from the church's own sermons | ⚪ Planned |
| **5. Learning** | Lesson, teacher approval, bilingual quiz before and after, results | 🟢 Tested, but no class has used it |
| | Learners on their own phones, classes and groups | ⚪ Planned |
| **For everything** | Accounts for owners, administrators and operators | 🟢 Tested |
| | Accounts for pastors | 🟢 Tested |
| | Roles for researchers, teachers and learners, and single permissions | ⚪ Planned |
| | Daily backups and optional cloud sync | 🟡 Partly built: backups are not encrypted, and sync was never tried with two real computers |

## What works today, step by step

SautiNexa opens with a welcome screen. The working screens can be light, or dark for a dimmed church.

![The welcome screen, with the SautiNexa logo and the sign-in form](docs/screenshots/01-welcome.png)

![Six steps: the preacher speaks, SautiNexa writes the words, finds and checks the verse, a person approves it, the church sees it, and SautiNexa keeps a record](docs/images/working-flow.png)

This is a working program, not a design. All the screens below are real, from version 0.17.0, and 0.18.0 only adds the Sheng choice. For the first ones, computer voices spoke a short sermon. With real speakers, Kiswahili still has more mistakes than English, as [What we measured](#what-we-measured) shows.

### Before the service. The pastor prepares

The pastor signs in to the **Pastor's Desk**, which has its own page and its own shortcut. They write the sermon, compare the passage in several Bibles, and keep private notes. It saves by itself.

![The Pastor's Desk: the sermon on the left, and Psalm 23 in Kiswahili and English on the right](docs/screenshots/12-pastors-desk.png)

Then they press **Send the passages**. Only the passages go to the operator, marked **Planned by the pastor**. Each one still waits for approval.

![Planned passages waiting in the live service](docs/screenshots/13-planned-passages.png)

### Steps 1 and 2. Speak and listen

The volunteer chooses the microphone and presses **Start listening**. The preacher speaks as usual. Words appear after each pause, and each line is marked **EN** for English or **SW** for Kiswahili.

<img src="docs/screenshots/03-live-transcription.png" width="420" alt="The live transcript, with lines marked EN and SW">

**A first trial for Sheng.** Many young people in Nairobi speak Sheng, a mix of Kiswahili, English and other languages. With **Automatic with Sheng (trial)**, SautiNexa keeps 60 common Sheng words and shows what they mean. Here a computer voice is speaking. No real Sheng speaker has tested it yet.

<img src="docs/screenshots/14-sheng-trial.png" width="420" alt="Three lines with Sheng words, and the meaning of each word below the line">

### Step 3. Find and check the verse

When the preacher names or quotes a passage, it appears under **Detected scripture** with its exact text. If SautiNexa had to guess, it says **Check this one**. Here it was not sure about Mathayo 5:3, so it asks the volunteer to compare.

<img src="docs/screenshots/04-scripture-detection.png" width="420" alt="Three passages waiting for the volunteer. Mathayo 5:3 has a gold border and says Check this one">

### Step 4. A person approves

The volunteer presses **Approve**, **Edit** or **Reject**. Nothing goes to the projector by itself.

<img src="docs/screenshots/05-scripture-approval.png" width="420" alt="Two approved passages, each with a Project button">

### Step 5. Show it to the church

The volunteer presses **Project**. The verse appears on the projector, and in a live stream if the church uses OBS, a free streaming program. A phone on the same Wi-Fi can change the slides. Here one tick box shows both languages, each from a real Bible.

![John 3:16 in Kiswahili on the left and English on the right](docs/screenshots/06-projector.png)

### Step 6. Keep the sermon record

After the service, SautiNexa suggests topics and key points from the transcript. The church can change them, search old sermons, and save a Word or PDF file. This test sermon was too short for topics, so only key points were suggested.

![The sermon record page](docs/screenshots/07-sermon-record.png)

### Step 7. Turn the sermon into a lesson

Press **Lesson and quiz**, then **Make a lesson**. SautiNexa copies the title, key points and approved verses. The teacher adds objectives, activities and questions to talk about, presses **Suggest questions**, and approves everything. Learners see nothing before that.

![A lesson draft on the left. On the right, quiz questions with the right answer marked](docs/screenshots/08-lesson.png)

Each learner does the quiz before the lesson, and again after it, on the same laptop. They write a nickname, never a full name, and can change between Kiswahili and English at any moment.

<img src="docs/screenshots/09-quiz.png" width="560" alt="A quiz question in Kiswahili: which word is missing from James 1:5">

The teacher then sees what changed, for each learner and each question. *The two learners in this picture are made up, and a script pressed their answers. No real class has used it yet.*

![Learning results: right answers before and after the lesson](docs/screenshots/10-results.png)

### Try it yourself in one minute

You need no microphone and no projector. Start SautiNexa, type `Warumi 8:28` in the box under **Detected scripture**, then press **Add**, **Approve** and **Project**. The small picture in the **Projector** panel shows what the church would see.

### For the judges

A new installation needs no password. The live service, projector, sermon record, lesson and quiz open directly.

Only the **Pastor's Desk** asks you to sign in, because it keeps private notes. To try it, with passwords that you choose:

1. Open **Settings** and make the owner account.
2. Under **People**, press **Add a person** and choose the role **Pastor**.
3. Sign out, choose **Pastor's Desk** on the sign-in page, and sign in as the pastor.

### The whole path in eight words

| Stage | What SautiNexa does | Works today? |
| --- | --- | --- |
| **Listen** | Takes sound from the microphone, on the laptop, and saves none of it | Yes |
| **Understand** | Writes the words, and decides if each line is Kiswahili or English | Yes, with more mistakes in Kiswahili |
| **Retrieve** | Finds the passage that was named or quoted, in the stored Bibles | Yes |
| **Verify** | Checks that the passage exists, marks doubt, and waits for a person | Yes |
| **Project** | Shows only the approved verse | Yes, but not tried with a real projector |
| **Preserve** | Keeps a record that can be searched and saved as Word or PDF | Yes |
| **Teach** | Turns the sermon into a lesson that a teacher approves | Yes, but no class has used it |
| **Measure** | Compares quiz answers before and after. This shows what people remember, not faith or spiritual growth | Yes, but no class has used it |

## Why SautiNexa?

Many good products do parts of this work. Some find verses offline, some help pastors to prepare, and some make lessons from sermons. **SautiNexa's idea is to join them into one path that works offline: preparation, live service, presentation, record and learning.**

In the public pages that we read on 28 December 2026, we did not find one product that joins live verses, approval by a person, the church's own record, and a Kiswahili and English quiz before and after the lesson, all offline. We have not tested those products. [Read the full comparison](docs/COMPETITIVE_POSITIONING.md), which also says where we are behind.

| Advantage | Status | What is true today |
| --- | --- | --- |
| **One connected workflow** | 🟡 Partly built | Preparation, live service, record and quiz work. Sharing between pastors is missing |
| **Kenyan English and Kiswahili** | 🟡 Partly built | It hears both. Kiswahili still has about 18 wrong words in 100. We have not compared it with other products |
| **Offline first** | 🟢 Tested | No paid online service is needed |
| **The church's own sermon knowledge** | 🟡 Partly built | Search with times works. Ask SautiNexa is planned |
| **Bible research with sources** | 🟡 Partly built | Search shows the exact verse and Bible. A pastor can compare the Bibles side by side. Cross-references are planned |
| **Team work with roles** | 🟡 Partly built | Four roles work: owner, administrator, pastor and operator. Shared drafts are planned |
| **A person controls every verse** | 🟢 Tested | Nothing is presented without approval, and an unclear verse is marked |
| **Affordable for small churches** | 🟡 Partly built | It runs on an ordinary laptop. The prices are a proposal, not tested with a church |

## What is planned

**There is no code for this section yet.** The details and the order are in [docs/ROADMAP.md](docs/ROADMAP.md).

### Pastor's Desk, second part

- **Team work.** A researcher adds passages and comments, and the senior pastor approves.
- **More for each sermon:** series, calendar, audience, further reading, and older versions to go back to.
- **Cross-references**, once we have data with a clear licence.

### Ask SautiNexa

A question such as "What did we teach about forgiveness?" would show the matching sermon lines, with date and time. If the archive has no answer, it would say so.

### Congregation Connect

People would scan a QR code and see approved verses, the outline and the quiz on their phones, over the church Wi-Fi, without internet.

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

```mermaid
flowchart TB
    subgraph laptop["The church laptop, works offline"]
        MIC["Microphone or mixer"] --> UI["Dashboard<br/>React and TypeScript"]
        UI <-->|"live connection"| API["Backend<br/>Python and FastAPI<br/>checks who may do what"]
        API --> SPEECH["Speech models<br/>English and Kiswahili"]
        API --> BIBLE["Ten stored Bibles"]
        API <--> DB[("SQLite<br/>church records")]
        API --> SCREEN["Projector window and OBS"]
    end
    PHONE["Phone remote<br/>same Wi-Fi, encrypted"] <--> API
    API <-. "optional, off by default" .-> CLOUD[("Online copy<br/>Neon PostgreSQL")]
```

**How data moves:** sound goes from the microphone to the speech models on the same laptop, and is then forgotten. Only words are saved. They leave the church's own network only if the owner connects cloud sync.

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
| Sheng, 20 sentences with 23 Sheng words, computer voice | 0.18.0 | 17 of the 23 words right with the Sheng choice, 5 without it |
| Automatic tests, on Linux | 0.18.0 | 574 backend and 72 dashboard tests passed. 2 were skipped |

The founder's earlier Kiswahili readings had 30 and 24 wrong words on 0.11.0, and 23 on 0.12.0. English is ahead, and Kiswahili is still improving. A church can repeat these tests with its own voices, on the **Check accuracy** page.

**What these numbers cannot say**

- The tests were made between 23 and 27 December 2026. The reading tests ran on the founder's Windows laptop, and the others on a Linux computer.
- The founder's readings are small demonstrations by one person, not an independent test.
- We have no measurement yet of sermons that mix both languages, of Kenyan names in the Bible, or of church noise.
- The 2 skipped tests need a PostgreSQL server. On 28 December they also passed, with PostgreSQL 16 on our Linux computer.
- On 28 December we also ran all tests of 0.15.0 from a fresh copy of the code, with the setup, start and test scripts below. That was PowerShell on Linux, not Windows.

The method and older results are in the [last phase report](docs/phase-9-report.md).

## Safety and privacy

- **Nothing reaches the screen without a person.**
- **Bible text is never generated.** It comes only from the stored Bibles.
- **Key points are copied, not written.** They are sentences from the transcript, so they never say what the preacher didn't say.
- **Sound is never saved.** Only the words are kept, on the church's own computer.
- **Only the writer can open a sermon on the Pastor's Desk.** The owner, administrators, operators and other pastors are refused, and automatic tests check this. The owner can still set a new password for a pastor, and the program then writes that in its list of events.
- **Accounts and roles** for owners, administrators, pastors and operators. Passwords are stored only in a scrambled form (scrypt). The backend checks every address, and refuses one that has no rule.
- **One church cannot open another church's records.** Automatic tests check this.
- **Learners are known by nicknames only.** Their results are never synced, and can be deleted. Before children use it, ask a parent or guardian.
- **Cloud sync is off** until the owner connects it. It then sends the church's records, with their transcripts, to an online database that the church chooses.

**Know these limits:** records and backups are not encrypted, so protect the laptop and the backup files. Sign-in starts only after the owner makes an account. Everything is explained in [docs/SECURITY_AND_PRIVACY.md](docs/SECURITY_AND_PRIVACY.md), and the roles in [docs/USER_ROLES_AND_PERMISSIONS.md](docs/USER_ROLES_AND_PERMISSIONS.md).

## Run it

**To use it:** download the [Windows installer](https://drive.google.com/file/d/1RivjeCHUiTaX7atjbURU56QmbAi7l_yJ/view?usp=sharing), unzip it, open it, and follow [docs/user-guide.md](docs/user-guide.md). You need 64-bit Windows 10 or 11, 8 GB of memory and about 2.5 GB of free space. The first start downloads about 775 MB of speech models, so it needs internet once.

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
| `docs/` | User guide, architecture, Bible licences, readiness check, and a report for each phase |

**Settings:** SautiNexa runs without any. `backend/.env.example` shows two that you can change: where the records are, and where backups go. The database is created and updated by itself.

**To make the installer** on Linux, with Python 3.13, Node.js and NSIS: `python3 installer/build.py`.

**If something goes wrong**

| What you see | What to do |
| --- | --- |
| Windows warns about the installer | Choose **More info**, then **Run anyway**. The installer is not signed yet |
| "Another SautiNexa is running" | Close the other one, or restart the computer |
| No words appear | Choose the right microphone, and wait for **Listening** before speaking |
| The dashboard says that it is behind | Close other programs, or choose one language in place of Automatic |

More help is in [docs/user-guide.md](docs/user-guide.md). A plan for showing SautiNexa in three minutes is in [docs/DEMO_PLAN.md](docs/DEMO_PLAN.md).

## Roadmap and pilot

| When | What |
| --- | --- |
| **Current release, 0.18.0** | First Sheng trial, Pastor's Desk, live service, presentation, sermon record, lesson and quiz |
| **Immediate priorities** | Test Sheng with real speakers. Try a real projector and OBS. Encrypt backups. Permissions for each role |
| **Next release** | Pastor's Desk, second part: sharing, comments, older versions, series and calendar |
| **After that** | Kiswahili tests with more Kenyan voices. Cross-references. Ask SautiNexa. Fairer quizzes before and after |
| **Later** | Congregation Connect, licence keys, M-Pesa, and other languages |

The reasons and sizes are in [docs/ROADMAP.md](docs/ROADMAP.md).

**We need a pilot.** No church or class has used SautiNexa yet. We are looking for one church and one class first, then five churches. We want to learn from pastors, media volunteers and teachers, count the wrong words and wrong verses, and see what learners remember.

**Today's limits**

- Kiswahili still has too many mistakes to sell the product.
- It has not been tried in a real service, with a church mixer, or with a real projector.
- The Pastor's Desk is new. No pastor has used it yet. Its sermons are only on one computer, so the pastor should save Word files.
- Learners take turns on one laptop, and both quizzes use the same questions.
- The readiness check, with every feature and its label, is in [docs/READINESS.md](docs/READINESS.md).
- On a real Windows laptop, 551 of 554 backend tests passed with version 0.15.0. We corrected the 3 causes in 0.15.1, one in the program and two in the tests, but have not run it there yet.
- The NIV and other modern Bibles are missing, because their publishers must give permission first.
- The menus are in English. Only the quiz is in both languages.

## How it was built with AI

SautiNexa was built with Claude, an AI assistant by Anthropic, which wrote most of the code. The founder set the goals and rules, made the product decisions, and tested it on their own laptop. The first code was saved on 22 December 2026.

The building itself was done by a team of AI agents:

- **One Claude coordinator** spoke with the founder and gave out the work.
- **A separate Claude agent for each phase** built and tested its part: foundation, transcription, languages, scripture, projection, sermon records, backup and sync, phone remote, and pilot. Another one helped to prepare this entry.
- **They shared** one code history, short project notes and a report for each phase, and sent each other messages when their work overlapped.
- **The founder tested and decided.** For example, they reported Kiswahili words that do not exist, and versions 0.13.0 and 0.14.0 came from that.

Claude helped to build SautiNexa. It is not inside it, and SautiNexa does not use it while running.

## About, help and contact

| About | Details |
| --- | --- |
| Made by | [your name], in Kenya, for the VisionTech Hackathon, December 2026 |
| Demo video | [link] |
| Pitch deck | [link] |
| Install and use it | [docs/user-guide.md](docs/user-guide.md) |
| Report a problem | Open an issue in this repository, with the version number and a screenshot. Leave out private church records |

## Credits and licences

| What | Licence |
| --- | --- |
| Parakeet TDT 0.6B v2, by NVIDIA, converted by the sherpa-onnx project | CC BY 4.0 |
| Omnilingual ASR 300M, by Meta. Changed to write only Latin letters | Apache-2.0 |
| Silero VAD, which finds speech | MIT |
| punct_cap_seg_47_language, by 1-800-BAD-CODE. Made smaller by us | Apache-2.0 |
| FLEURS, by Google. Letter patterns and one short recording | CC BY 4.0 |
| Kiswahili word counts, made by us from the Kiswahili Wikipedia and the Neno Bible | CC BY-SA 4.0 |
| King James, Berean Standard, World English, American Standard, Young's Literal, Darby, Revised (1895) and Webster Bibles | Public domain. Printing the King James in the United Kingdom needs permission |
| Free Bible Version, © 2018 Dr. Jonathan Gallagher | CC BY-SA 4.0 |
| Biblica® Toleo Wazi Neno: Bibilia Takatifu™, © 1984, 1989, 2009, 2015 Biblica, Inc. | CC BY-SA 4.0 |

All Bible texts were downloaded from eBible.org. All parts by others, with their licences, are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), and the Bible licences in [docs/bible-versions.md](docs/bible-versions.md).

SautiNexa's own code: © 2026 [your name]. No open-source licence has been chosen, so please ask before you reuse it.
