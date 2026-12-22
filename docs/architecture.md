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
| One speech library, sherpa-onnx, instead of faster-whisper | It runs Whisper and also the Kiswahili model below. |
| Whisper for English, Omnilingual for Kiswahili | Whisper was poor at Kiswahili in our test. See `phase-2-report.md`. |
| The language is found from spelling | The Kiswahili model writes down the sounds of both languages, with the time of each letter. A small table of letter patterns shows which language each word looks like, and where it changes. No extra AI model is needed. |
| English parts are then written by Whisper | It writes better English, with capital letters and punctuation. If its text looks wrong, the other model's text is kept. |
| Each line has its own language and confidence | One service can use both languages. |
| Speech recognition has its own thread | If the computer falls behind, sound waits in a queue. It is not dropped. |
| Sound is never saved | It is private and large. Only the words are kept. |
| The live connection checks which page is asking | Otherwise any website open in the browser could connect to it. |
| The backend answers only this computer | There is no sign-in yet, so it must not be reachable from the network. |

## Tables

Phase 1 added `churches`, and `services`, where each service belongs to one church. Phase 2 added
`audio_sessions`, one for each press of Start listening, and `transcript_segments`, one for each line
of text. A session records which model wrote its text, so models can be compared later. Phase 3
added the language of each line, and how certain it is. The other tables in the product brief will be added in the phase that first uses them, so that each is
designed around working features.

Each service is read through its church, and a test checks that one church's list never shows
another's. That is not access control. Real separation between churches needs user accounts, which
must exist before SautiNexa runs on a network or in the cloud.

## Libraries and licences

These are the libraries we chose directly. Each was the newest version on 22 December 2026,
except that Python 3.11 gets an older NumPy.

| Library | Why we need it | Licence |
| --- | --- | --- |
| FastAPI | Builds the API and checks incoming data | MIT |
| Uvicorn | Runs the API | BSD-3-Clause |
| SQLAlchemy | Reads and writes the database, and also supports PostgreSQL | MIT |
| Alembic | Applies database migrations | MIT |
| pydantic-settings | Reads settings from `.env` | MIT |
| websockets | Carries live audio and text | BSD-3-Clause |
| sherpa-onnx | Runs the speech models | Apache-2.0 |
| NumPy | Handles sound as numbers | BSD-3-Clause and others |
| React | Builds the dashboard | MIT |
| Lucide | Icons | ISC |
| Vite, Tailwind CSS, TypeScript | Build and style the dashboard | MIT, MIT, Apache-2.0 |
| pytest, HTTPX2, Ruff, Vitest, Testing Library, jsdom | Testing only | MIT or BSD-3-Clause |

Speech models, downloaded by setup from the sherpa-onnx project on GitHub:

| Model | Use | Licence |
| --- | --- | --- |
| Whisper base (OpenAI) | English | MIT |
| Omnilingual ASR 300M (Meta) | Kiswahili | Apache-2.0 |
| Silero VAD | Finds speech | MIT |

`letter_patterns.json` was made from the training transcripts of FLEURS (Google, CC BY 4.0), plus a
short list of church words. That licence allows commercial use, but the product must credit FLEURS.
The script is `backend/tools/build_language_table.py`.

Setup changes one part of the Omnilingual model, so that it writes only Latin letters. Its licence
asks us to say so if we give the changed model to others.

All of these allow commercial use, as long as their licence notices are included with the product.
One build tool that Tailwind brings in, `lightningcss`, uses MPL-2.0, which asks you to share changes
only if you modify that tool itself.

**Bible text is the main licensing risk ahead.** Many modern translations need written permission
or a paid licence for commercial software, and the rules differ by country. Settle which English and
Kiswahili translations you may use before Phase 4. No Bible text is included today.
