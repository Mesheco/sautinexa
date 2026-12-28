# Third-party notices

SautiNexa uses work by other people. This page names each part and its licence. Checked in December 2026. It is general
information, not legal advice, so ask a lawyer before you sell SautiNexa.

Four licences ask us to give credit:

- **Parakeet TDT 0.6B v2** by NVIDIA, CC BY 4.0. Converted for sherpa-onnx by the sherpa-onnx project.
- **FLEURS** by Google, CC BY 4.0. We made letter patterns from its transcripts, and use a part of one recording.
- **Free Bible Version**, © 2018 Dr. Jonathan Gallagher, CC BY-SA 4.0. The words are unchanged.
- **Biblica® Toleo Wazi Neno: Bibilia Takatifu™**, © 1984, 1989, 2009, 2015 Biblica, Inc., CC BY-SA 4.0. The words are
  unchanged. The original work is free at www.biblica.com and open.bible.

The Kiswahili word counts also come from the **Kiswahili Wikipedia**, by its writers, CC BY-SA 4.0.

Licence texts: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode) and
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode).

**SautiNexa's own code, name and logo are not covered by these licences.**

## Libraries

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

**Bible texts have their own licences.** [docs/bible-versions.md](docs/bible-versions.md) lists them. The Kiswahili Bible is
CC BY-SA 4.0: keep its copyright notice, and if you change its words, share the changed text under
the same licence and remove the Biblica name. The rest of SautiNexa does not fall under it, because
the text is kept as a separate file. That is our reading, so ask a lawyer before you sell SautiNexa.
