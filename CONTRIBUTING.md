# Contributing to Prevalens

Thank you for helping. Prevalens is used by students on their own theses, so the rules below are mostly
about keeping their data safe and their rankings honest.

## Before you start

- Open an issue first for anything larger than a small fix, so we can agree on the approach.
- Bugs: use the bug report template. Say which operating system, how you installed the app, and what
  you expected. Never attach your database, backups or exports: they hold your research records.

## Setting up

Follow the install steps in [README.md](README.md), then:

```bash
.venv/bin/python3 -m pytest          # macOS, Linux
.venv\Scripts\python.exe -m pytest   # Windows
cd desktop && npm run typecheck
```

For live-reloading pages, run the backend and the Vite dev server together, with a practice data folder so
nothing touches your own database:

```bash
THESIS_STUDIO_DATA=/tmp/prevalens-practice .venv/bin/python3 -m thesis_studio.server --port 8765 --dev-token dev --no-static
cd desktop && npm run dev            # then open http://localhost:5173/?token=dev
```

On Windows PowerShell set the variable with `$env:THESIS_STUDIO_DATA = "$env:TEMP\prevalens-practice"`.

## Rules for changes

- **Every write goes through `thesis_studio/services`** and is recorded in the change log with who made it
  (the student, Claude through the MCP server, an import). The pages and the MCP server never write SQL.
- **Nothing is deleted.** Records are archived, corrected (the history keeps the old wording) or switched off.
- **Schema changes are new numbered migrations** in `thesis_studio/db/migrations` (for example
  `0007_<name>.sql`), and must run safely on a database that already holds data. The app backs up the
  database before it migrates.
- **What Claude may not do stays enforced in the services**, not only in the MCP tool descriptions: change
  weights, rubrics, gate rules, the budget or the profile; score "interest"; review its own scores.
- **No personal data in the code.** Names, universities, supervisors, countries, currencies and email
  addresses come from the student's profile at setup. Never ship a default contact email or API key.
- **No API keys in the repository.** Optional keys and emails come from Settings or environment variables.
- **Tests.** Add or update tests with every change; `python -m pytest` must pass. The ranking engine
  (`thesis_studio/ranking`) is pure functions: test it without a database.
- **Field packs** (`thesis_studio/research/packs`) are checked by `packs.validate`; read the README in that
  folder before adding one.
- Keep the wording plain: the app is written for students who are new to research.

## Changing the app's name

Change `"productName"` in `desktop/package.json`, then run the setup file again. It rebuilds the pages and makes
a shortcut with the new name; delete the old shortcut yourself. Use only characters a file name can hold.

These places cannot read that value, so edit them by hand:

- `README.md`, `DESIGN.md`, this file, `LICENSE` and `.github/ISSUE_TEMPLATE/bug_report.md`;
- `name`, `authors` and the links in `pyproject.toml`, and `name` and `author` in `desktop/package.json`;
- the file name `Start Prevalens.bat`;
- the link to this repository in `ConnectClaude` in `desktop/src/components/ui.tsx`, and the address in `README.md`, if
  the repository is renamed too;
- the folder name in the backup example in `setup.sh`;
- `docs/example-for-supervisor.pdf`: its last line has the name. Load the example again, choose **Export for supervisor**
  on the Compare page and print that page to PDF. `docs/example.md` and `docs/images/compare.png` do not show the name.

Do not change `DATA_FOLDER` in `thesis_studio/config.py` and `desktop/electron/main.cjs`: people's data is in that
folder, and the README's paths to it stay as they are. The package `thesis_studio`, the connector
`thesis-studio`, the backup task and the `PREVALENS_...` settings also keep their names.

## Pull requests

- One topic per pull request, with a short description of what changed and why.
- Include screenshots for changes to the pages.
- Run the tests and the desktop type check before you open it.

By contributing you agree that your contributions are licensed under the MIT License (see [LICENSE](LICENSE)).
