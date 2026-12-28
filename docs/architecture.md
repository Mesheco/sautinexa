# How SautiNexa is built

```text
Browser dashboard            Python backend              Local file
React, port 5173   -- /api -->  FastAPI, port 8000  -->  SQLite database
```

Live audio takes its own path:

```text
Microphone -> browser (16 kHz) -> live connection -> find speech -> speech model -> SQLite
                                                                         |
                                            words appear in the dashboard
```

And so does the projector:

```text
Operator presses a button -> backend checks it -> live connection -> projector window, OBS, preview
```

A phone or another computer on the same Wi-Fi comes in through a separate door:

```text
Phone or computer -- encrypted, port 8443 --> the door --> who is it, and may they? --> the same backend
```

When SautiNexa is installed, one program gives the browser both the dashboard and the backend, on port 5173.
The two servers in the drawing are for working on the code.

The dashboard is what the operator sees. It asks the backend for everything, and only the backend
touches the database. Both run on your own computer, so nothing needs the internet after setup.

## Decisions so far

| Decision | Reason |
| --- | --- |
| The backend is in Python | The newest Jac has no Windows version yet, and Python fits the speech tools planned for Phase 2. Each area has its own file, so Jac can be added later. |
| No Tauri desktop window yet | It also needs Rust and Microsoft's C++ build tools. The same dashboard can go inside it later. |
| Records have random IDs | Two computers working offline will not create the same ID, which matters when they synchronise in Phase 7. |
| Times are saved in UTC | Each computer then shows them in its own time zone. |
| The database changes only through migrations | An update can add tables without losing a church's records. |
| The browser captures the sound | It already lists every microphone and mixer, asks permission, and converts the sound. No extra Windows audio library is needed. |
| Audio is cut at pauses, not in overlapping pieces | Overlapping pieces hear some words twice, and those then have to be removed. A cut at a pause does not split a word. Speech without a pause is cut after 25 seconds. |
| One speech library, sherpa-onnx, instead of faster-whisper | It runs both of the models below. |
| Parakeet for English, Omnilingual for Kiswahili | Parakeet replaced Whisper in 0.7.0, because it made far fewer mistakes in our tests and does not invent sentences. See `phase-6-report.md`. Whisper was also poor at Kiswahili. |
| The language is found from spelling | The Kiswahili model writes down the sounds of both languages, with the time of each letter. A small table of letter patterns shows which language each word looks like, and where it changes. No extra AI model is needed. |
| English parts are then written by Parakeet | It writes better English, with capital letters and punctuation. If it misses many words, the other model's text is kept. |
| Kiswahili letters are turned into words with a list of 136,000 words | The Kiswahili model writes sounds, not words. The list is counted from Kiswahili text, so nothing is learned from church data and it works offline. See `speech/spelling.py`. |
| Marks and capitals never change a word | A small model proposes the marks, and full stops need a second check. The record must show what was said, so grammar is not corrected. See `speech/writing.py`. |
| Without ONNX Runtime, Kiswahili falls back to the old way | A computer where that library does not load can still listen, with more mistakes. |
| Each line has its own language and confidence | One service can use both languages. |
| Speech recognition has its own thread | If the computer falls behind, sound waits in a queue. It is not dropped. |
| Sound is never saved | It is private and large. Only the words are kept. |
| The live connection checks which page is asking | Otherwise any website open in the browser could connect to it. |
| The backend answers only this computer, and the Wi-Fi has its own door | The door opens only after the owner has made an account and turned it on. |
| Every address has a rule in `backend/app/access/rules.py`, and one without a rule is refused | A new feature cannot be left open by accident. A test asks for every address as each kind of person. |
| Sign-in is off until the owner makes an account | An update never locks anybody out. |
| Accounts stay on each computer | Passwords never leave it in a backup or online. |
| Phones connect with a code that works once | A helper needs no password, and one phone can be disconnected without affecting others. |
| A phone that only changes slides does not get the transcript | It may be a borrowed phone. |
| The computer makes its own certificate | A certificate that phones trust needs a public address and the internet. Without encryption, passwords could be read on the Wi-Fi. The price is a warning the first time. |
| The phone remote is a web page, not an Android app yet | Nothing must be installed, and it also works on other phones. An app can later know the certificate from the square, and then there is no warning. |
| Backups, speech models and the codes for cloud sync only at the church computer | They touch every church, or are secret. |

| The installer brings its own Python and libraries | The church computer needs no other programs, and another Python on it cannot get in the way. |
| It installs for one Windows user, without an administrator | Fewer questions, and it cannot damage the rest of the computer. |
| Installed, records are in `%LOCALAPPDATA%\SautiNexa` | An update replaces the program's folder and cannot touch them. |
| Accuracy is measured by reading a known text aloud | It needs no saved sound, and nobody has to write out a sermon by hand. |
| The results of a service hold only numbers | They can be sent to somebody who helps, without anything private. |
| Results do not sync | They describe one computer and its microphone. |
| A corrected line keeps its first words | The mistakes are then examples for choosing a better speech model later. |
| A chapter that was not understood ends the one before | Otherwise "verse 31" could be put in the wrong book. |
| References are found by fixed rules, not AI | The same words always give the same answer, and it cannot invent a verse. |
| Every reference is checked against the Bibles before it is shown | A chapter or verse that does not exist is never offered. |
| Quotations are found by comparing words with real Bible text | It works offline and takes a few thousandths of a second for each line. |
| Bible text is in the database, loaded from files | Another licensed Bible is one more file and one entry in `bibles.json`. |
| Only the operator's buttons can change the slide | The code that listens has no way to reach the code that holds the slide. A test listens to new scripture and checks that the slide stays. |
| A slide keeps its own copy of the verses | Changing the Bible, or anything else, does not change what people are reading. |
| Long passages are divided by letters, and the projector shrinks text that still does not fit | Every page shows the same slide, and no words are ever cut off. |
| Two languages are the same verses from two Bibles, never a translation made here | Nobody has to check whether AI translated scripture rightly. Both sides turn the page together, and Kiswahili stays on the left. |
| The projector keeps its last slide if the connection drops | People should not see an error. After a restart of SautiNexa the screen starts empty, so last week's verse cannot appear. |
| The projector is a browser window, and OBS opens the same page | No extra program is needed. It can move into the Tauri desktop app later. |
| Pictures are kept in the database, and SVG is refused | A backup includes them. An SVG file can contain code. |
| Key points are chosen from the transcript, not written by AI | A chosen sentence can be a poor choice, but it is never something that the preacher did not say. It works offline, in both languages, and needs no large download. A local AI model can be added later as another source of suggestions. |
| Topics are found by counting words from a table | The same transcript always gives the same topics, and anyone can add a topic to `backend/app/sermons/topics.py`. |
| "Word for word" is checked against the transcript each time | It cannot stay on a sentence that somebody changed. |
| Search reads every line, without a search index | It is simple, and quick enough. `phase-6-report.md` has the times. |
| Word and PDF are made from one list of paragraphs | Both files always say the same. |
| A backup leaves out the Bibles | They come with SautiNexa, so a backup is small. They are loaded again after a restore. |
| A restore prepares everything in a separate file, then replaces the data in one step | If the file is damaged or the power fails, the old data stays. |
| Backups are outside the program's folder, and not in Documents | Deleting SautiNexa keeps them, and OneDrive does not upload them without anyone deciding so. |
| Backups are not encrypted | A forgotten password would lose the records. The page and the README warn about it. |
| Speech models are checked against known fingerprints | It finds a damaged file without internet. |
| Sync compares records with what both sides last agreed on, instead of keeping a list of changes | Nothing is missed after a crash, a lost connection or a restore. A year of services takes about a second to compare. |
| Two different versions of a person's words are never joined or chosen by the program | A person sees both and decides. |
| Each church has its own database user, and PostgreSQL refuses other churches' rows | A mistake in SautiNexa cannot show one church's records to another. |
| The online copy is one table of records, not a copy of every local table | Computers with slightly different versions can still share it. |
| Sync visits the database rarely | Each visit wakes Neon for five minutes, and the free plan has 100 working hours a month. |
| The connection code is in its own file | It never gets into a backup, which is not encrypted. |
| Approving sends back what was on the screen | If a passage changed while the operator was reading, it is not approved. |

## Lessons and quizzes (0.15.0)

- **Fixed rules, no language model.** A model would be a large download, slow on ordinary laptops, and
  could write something untrue about a verse. `app/learning/questions.py` only copies stored verses,
  takes a word out, or offers other references. `matches_the_bible` checks this again at approval.
- **A lesson is a copy.** What a teacher approved cannot change because the sermon record changed.
- **Changing an approved lesson needs its results to be deleted**, or before and after would be about
  different questions.
- **Not synced.** Results say how a person did, so they stay on one computer and in its backups.
- **No learner accounts.** Learners take turns on the operator's screen. Their own phones would need a
  narrow learner role, so that comes later.
- **A missing word is a small change to a verse.** The quiz names the Bible, and shows the whole verse
  after the second quiz. We read the licences as allowing this, so ask a lawyer before you sell it.

## Planned: Pastor's Desk and permissions (not built)

This is a proposal from 28 December 2026. It adds to what exists and changes no stored record.

- **Permissions in place of a ladder.** Each address asks for one permission, not a level.
- **Drafts stay apart from approved sermons.** The live service sees only a fixed, approved copy.
- **Planned and heard verses are two lists.** Both still need a press of Project.
- **New tables:** `permissions`, `sermon_series`, `sermon_drafts`, `sermon_versions`, `sermon_passages`,
  `sermon_notes`, `sermon_shares`, `sermon_comments`, `approved_sermons` and `cross_references`.
- **Safe changes.** One small migration at a time, a backup first, and a test that updates an old database.
- **To solve first:** accounts belong to one computer and are not in backups, so drafts must not sync until
  their author is known on every computer.

The order is in [ROADMAP.md](ROADMAP.md), and the roles in
[USER_ROLES_AND_PERMISSIONS.md](USER_ROLES_AND_PERMISSIONS.md).

## Tables

Phase 1 added `churches`, and `services`, where each service belongs to one church. Phase 2 added
`audio_sessions`, one for each press of Start listening, and `transcript_segments`, one for each line
of text. A session records which model wrote its text, so models can be compared later. Phase 3
added the language of each line, and how certain it is. Phase 4 added `bible_translations`,
`bible_verses`, and `scripture_detections`, which keeps each passage, what was heard, what SautiNexa
first understood, and the operator's decision. Each church also has its chosen Bibles.
Phase 5 added `church_styles` and `church_images` for the design of the slides, and
`projected_slides`, which keeps each passage that was shown, and when. Phase 6 added
`sermon_records`, one for each service, with the title, preacher, summary, topics and key points. Phase 7 added
`sync_links`, `sync_rows` and `sync_conflicts`, which say what this computer and the online copy last
agreed on, and what a person must decide. The other tables in the product brief will be added in the phase that first uses them, so that each is
designed around working features.

Phase 8 added `campuses`, and `users`, `memberships`, `sign_ins`, `access_events` and
`local_settings`, which belong to the computer and never leave it.

Phase 9 added `listening_measurements`, `voice_tests` and `service_checks`, and the first words of a corrected
line.

Each service is read through its church, and each person reaches only the churches that they belong to.
The owner of the computer reaches all of them. On the computer itself, somebody with full use of Windows
could still open the data file, because it is not encrypted.

## Libraries and licences

These are the libraries we chose directly. Each was the newest version on the day it was
added, 22 or 23 December 2026, except that Python 3.11 gets an older NumPy.

| Library | Why we need it | Licence |
| --- | --- | --- |
| FastAPI | Builds the API and checks incoming data | MIT |
| Uvicorn | Runs the API | BSD-3-Clause |
| SQLAlchemy | Reads and writes the database, and also supports PostgreSQL | MIT |
| Alembic | Applies database migrations | MIT |
| pydantic-settings | Reads settings from `.env` | MIT |
| websockets | Carries live audio and text | BSD-3-Clause |
| sherpa-onnx | Runs the speech models | Apache-2.0 |
| ONNX Runtime, with FlatBuffers, Protocol Buffers and packaging | Runs the Kiswahili model so that all its letters can be seen, and the punctuation model | MIT, Apache-2.0, BSD-3-Clause, Apache-2.0 or BSD-2-Clause |
| msvc-runtime, on Windows only | Microsoft files that ONNX Runtime needs | Microsoft lets you give them out with a program if you have a licence for Visual Studio. The Community edition is free for small companies |
| NumPy | Handles sound as numbers | BSD-3-Clause and others |
| python-docx, with lxml | Writes Word files | MIT, BSD-3-Clause |
| ReportLab, with Pillow and charset-normalizer | Writes PDF files | BSD, MIT-CMU, MIT |
| pg8000, with scramp, asn1crypto and python-dateutil | Connects to the online database | BSD-3-Clause, MIT-0, MIT, BSD-3-Clause |
| cryptography, with cffi and pycparser | Makes the certificate for the encrypted connection | Apache-2.0 or BSD-3-Clause, MIT-0, BSD-3-Clause |
| psutil | Measures processor and memory use | BSD-3-Clause |
| segno | Draws the square that a phone scans | BSD-3-Clause |
| React | Builds the dashboard | MIT |
| Lucide | Icons | ISC |
| Vite, Tailwind CSS, TypeScript | Build and style the dashboard | MIT, MIT, Apache-2.0 |
| pytest, HTTPX2, Ruff, Vitest, Testing Library, jsdom | Testing only | MIT or BSD-3-Clause |

The installer also carries Python itself (PSF licence), from the Python Software Foundation's package on
nuget.org. It is made with NSIS (zlib licence). `licences.txt` in the installed folder has the licence texts.

Speech models, downloaded by setup or at the first start from the sherpa-onnx project on GitHub:

| Model | Use | Licence |
| --- | --- | --- |
| Parakeet TDT 0.6B v2 (NVIDIA), converted by the sherpa-onnx project | English | CC BY 4.0. Commercial use is allowed, but the product must credit NVIDIA |
| Omnilingual ASR 300M (Meta) | Kiswahili | Apache-2.0 |
| Silero VAD | Finds speech | MIT |

Comes with SautiNexa, in `backend/app/speech`:

| File | Made from | Licence |
| --- | --- | --- |
| `punctuation/` | punct_cap_seg_47_language by 1-800-BAD-CODE, made smaller by `tools/shrink_punctuation.py` | Apache-2.0. We must say that we changed it |
| `kiswahili_words.npz`, `kiswahili_writing.npz` | Counts of words in the Kiswahili Wikipedia (1 November 2023) and the Neno Bible, by `tools/build_words.py` and `tools/build_punctuation.py`. No sentences are in them | Both texts are CC BY-SA 4.0. Credit them, and share these two files under the same licence. Ask a lawyer before selling if this matters to you |

`letter_patterns.json` was made from the training transcripts of FLEURS (Google, CC BY 4.0), plus a
short list of church words. That licence allows commercial use, but the product must credit FLEURS.
The script is `backend/tools/build_language_table.py`.
`kiswahili_example.wav` is three and a half seconds of one FLEURS recording, under the same licence.

The PDF font is Gentium Plus by SIL International, under the SIL Open Font License. It may be sold as
part of a product, but not by itself. Keep `backend/app/sermons/fonts/OFL.txt` beside it.

Setup changes one part of the Omnilingual model, so that it writes only Latin letters. Its licence
asks us to say so if we give the changed model to others.

All of these allow commercial use, as long as their licence notices are included with the product.
One build tool that Tailwind brings in, `lightningcss`, uses MPL-2.0, which asks you to share changes
only if you modify that tool itself.

**Bible texts have their own licences.** `bible-versions.md` lists them. The Kiswahili Bible is
CC BY-SA 4.0: keep its copyright notice, and if you change its words, share the changed text under
the same licence and remove the Biblica name. The rest of SautiNexa does not fall under it, because
the text is kept as a separate file. That is our reading, so ask a lawyer before you sell SautiNexa.
