# SautiNexa

SautiNexa will listen to a live sermon, find the Bible references, and let an operator approve
each verse before it is projected.

This is version 0.1.0, the Phase 1 foundation. You can set up churches and services. It does not
listen, transcribe, detect scripture or project yet.

## Set up on Windows 11

Do these steps in order. If a step shows red text, stop there and copy the whole message.

**1. Put the folder in a simple place.** Unzip it so that you have `C:\Projects\sautinexa`. Avoid
OneDrive folders, because syncing can lock the database.

**2. Open it in VS Code.** Choose File > Open Folder and pick `sautinexa`. If VS Code asks whether
you trust the authors, choose Yes. If it offers the recommended extensions, choose Install.

**3. Open PowerShell inside VS Code** with Terminal > New Terminal, then type:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

Windows blocks downloaded scripts by default. This allows them in this one window only. You will
see no message, or a question to which you answer `Y`.

**4. Check your computer.**

```powershell
.\scripts\check.ps1
```

You should see five green `OK` lines, for Python, Node.js, npm, Git and PowerShell. A red line
includes the command that installs the missing program. After installing something, close VS Code,
open it again, and repeat steps 3 and 4.

**5. Install SautiNexa's libraries.** This needs internet and can take a few minutes.

```powershell
.\scripts\setup.ps1
```

The last line should be `Setup finished.`

**6. Start it.**

```powershell
.\scripts\start.ps1
```

Your browser opens http://127.0.0.1:5173 and shows "Set up your church". At the bottom left,
Backend should say Connected and Database should say Ready. Press `Ctrl+C` in the terminal to stop.

Next time, you only need steps 3 and 6. In VS Code, `Ctrl+Shift+B` also starts SautiNexa without
step 3.

## Run the tests

```powershell
.\scripts\test.ps1
```

The last line should be `All checks passed.` Tests use a temporary database, not your data.

## Where things are

| Folder or file | What it holds |
| --- | --- |
| `backend/app/` | The Python backend: settings, database tables, and the API |
| `backend/migrations/` | The history of changes to the database tables |
| `backend/tests/` | Backend tests |
| `backend/data/sautinexa.db` | Your data. Created by setup, and never sent to Git |
| `frontend/src/` | The React dashboard and its tests |
| `scripts/` | The PowerShell commands above |
| `docs/architecture.md` | How the parts fit together, and why |
| `docs/phase-1-report.md` | What was built and tested in Phase 1 |

With SautiNexa running, http://127.0.0.1:8000/docs lists every backend address and lets you try it.
That page needs internet, because it loads its design from another website.

**Back up your data:** stop SautiNexa, then copy the `backend\data` folder.

## Change a database table

Edit `backend/app/models.py`, then run these from the `backend` folder:

```powershell
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe the change"
.\.venv\Scripts\python.exe -m alembic upgrade head
```

The first command writes a new file in `migrations/versions`. Read it before you run the second.
