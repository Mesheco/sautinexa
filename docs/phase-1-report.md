# Phase 1 report: foundation

22 December 2026, version 0.1.0

## What works

- The operator dashboard, in the browser: set up a church, add services, and switch between them.
- A FastAPI backend that saves everything in a SQLite database on the same computer.
- A health check at `/api/health`, which the dashboard asks every five seconds. If the backend
  stops, the dashboard says so and reconnects when it returns.
- PowerShell scripts to check, set up, start and test SautiNexa, plus VS Code settings.

## Test results

All of this ran on Linux with Python 3.13.18, Node.js 22.24.0 and PowerShell 7.5.4.
**Nothing has been run on Windows 11 yet.** Your first run is that test.

| Check | Result |
| --- | --- |
| Backend tests: API, database rules, migrations, health check | 19 of 19 passed |
| Dashboard tests: first setup, errors, switching church, reconnecting | 5 of 5 passed |
| Python style check, TypeScript check and dashboard build | Passed |
| All four PowerShell scripts, from a folder with a space in its name | Worked |
| Real use in Chrome: added a church and two services, then reloaded | Saved and shown, with no browser errors |
| Stopped and started SautiNexa again | The data was still there |
| Stopped the backend while the dashboard was open | The dashboard explained the problem |
| Pressed Ctrl+C in the terminal | Both programs stopped |

## Commands executed

```powershell
.\scripts\check.ps1
.\scripts\setup.ps1
.\scripts\start.ps1
.\scripts\test.ps1
```

`setup.ps1` runs `python -m venv`, `pip install`, `alembic upgrade head` and `npm ci`. `start.ps1`
runs `alembic upgrade head`, `uvicorn` and `vite`. `test.ps1` runs `ruff`, `pytest`, `vitest`,
`tsc` and `vite build`.

## Files created

```text
.gitattributes
.gitignore
.vscode/extensions.json
.vscode/settings.json
.vscode/tasks.json
README.md
backend/.env.example
backend/alembic.ini
backend/app/__init__.py
backend/app/config.py
backend/app/database.py
backend/app/main.py
backend/app/models.py
backend/app/routers/__init__.py
backend/app/routers/churches.py
backend/app/routers/health.py
backend/app/schemas.py
backend/migrations/env.py
backend/migrations/script.py.mako
backend/migrations/versions/0001_create_churches_and_services.py
backend/pyproject.toml
backend/requirements-dev.txt
backend/requirements.txt
backend/tests/conftest.py
backend/tests/test_churches.py
backend/tests/test_database.py
backend/tests/test_health.py
docs/architecture.md
docs/phase-1-report.md
frontend/index.html
frontend/package-lock.json
frontend/package.json
frontend/public/icon.svg
frontend/src/App.test.tsx
frontend/src/App.tsx
frontend/src/api.ts
frontend/src/components/EntryForm.tsx
frontend/src/components/ServiceList.tsx
frontend/src/components/StatusBar.tsx
frontend/src/components/Workspace.tsx
frontend/src/index.css
frontend/src/main.tsx
frontend/src/useHealth.ts
frontend/tsconfig.json
frontend/vite.config.ts
scripts/check.ps1
scripts/common.ps1
scripts/setup.ps1
scripts/start.ps1
scripts/test.ps1
```

## Known limitations

- There is no listening, transcription, scripture detection or projection. Those panels say so.
- There is no sign-in. Anyone using this computer can open SautiNexa, and the database file is not
  encrypted.
- Churches and services can be added, but not renamed or deleted.
- It runs in the browser from the terminal. There is no Windows installer.
- Setup needs internet once. After that, SautiNexa works offline.

## Next task

Run it on your Windows 11 computer by following `README.md`. Phase 2 (microphone capture and
transcription) starts only after you confirm that this works.
