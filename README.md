# Prevalens

**Choose a thesis topic you can defend.** Prevalens is a desktop app for postgraduate students in health
and the biological sciences (epidemiology, microbiology, biotechnology, zoology, botany, ecology). It keeps
the papers you find and the searches you run, helps you check ideas cell by cell on a topic map, frames each
candidate's research question and study design, costs it against your budget if you set one, and ranks your
topics openly. Every score has a written reason. A score Claude proposes must also name the rubric step it
matches and at least one paper; for your own scores, papers are optional. A robustness check shows which
topics stay on top when the weights and scores move.

You can use the app without Claude: add or import papers, get publication counts from OpenAlex, score and rank
topics. **Searching for papers needs Claude Desktop today.** A local MCP server lets Claude search the
literature, add papers, check cells and propose scores in the same database, while the rules that matter
(weights, budget, your interest score, reviewing scores, the final choice) stay yours.

*Prevalens* joins *prevalence* and *lens*. The app was called Thesis Studio before version 0.8, which is why
the Python package is `thesis_studio` and the MCP connector is `thesis-studio`.

> Status: version 0.10.0. Developed and used daily on Windows 10/11. macOS and Linux are supported by the
> install scripts and the code paths, but **have not been tested yet**: reports are very welcome.

## Contents

- [Install](#install): Windows, macOS, Linux
- [First run](#first-run)
- [Connect Claude Desktop (MCP)](#connect-claude-desktop-mcp)
- [A tour of the pages](#a-tour-of-the-pages)
- [How the ranking works](#how-the-ranking-works)
- [Where your data lives](#where-your-data-lives)
- [Backups and restore](#backups-and-restore)
- [Privacy](#privacy)
- [Development](#development)
- [License](#license)

## Install

You need:

- **Python 3.12 or newer** ([python.org](https://www.python.org/downloads/); on Windows keep "py launcher" ticked)
- **Node.js 20 or newer** with npm ([nodejs.org](https://nodejs.org/)), to build the pages and run the Electron window
- **git**, to download the app (and, optionally, for off-site backups)

Then download the code:

```bash
git clone https://github.com/necrosjin/prevalens.git
cd prevalens
```

### Windows

Double-click `setup.bat` (or run it in a terminal). It:

1. creates a Python environment in `.venv` and installs the pinned packages from `requirements.txt`;
2. installs the desktop app's packages (Electron, React) and builds the pages;
3. makes a **Prevalens** shortcut in this folder;
4. registers a daily backup in Task Scheduler (see [Backups](#backups-and-restore)).

Start the app with the **Prevalens** shortcut (drag it to the taskbar if you like) or `Start Prevalens.bat`.
Running `setup.bat` again is safe: it repairs the installation and never touches your data.

### macOS and Linux (untested)

```bash
./setup.sh        # Python environment, desktop packages, the built pages
./start.sh        # start the app
```

`setup.sh` looks for `python3.13`, `python3.12` or `python3` (3.12 or newer); set `PYTHON=/path/to/python3.12`
to choose one. On Linux, Electron needs the usual desktop libraries (GTK 3, NSS); most desktop distributions
have them. For the daily backup, add a cron job (see [Backups](#backups-and-restore)).

## First run

The first time it opens, Prevalens asks five questions on one screen. You can change every answer later in
**Settings**, but the subject only until work is built on it:

| Question | Used for |
|---|---|
| Subject | Your topic map and the seven topic lenses, worded for your field. "Another subject" works without them: you type its name |
| Degree (Bachelor's, Master's or PhD) | The starting weights: a proposal you can change. Changing the degree later leaves your weights alone |
| Country | Your currency, the regions, "research from your country" counts, the wording of the feasibility checks |
| When you must finish (optional) | The time check: a topic passes when the months it needs fit in the months left. With no date, you or Claude judge it by hand |
| What you can already use (optional) | The "uses your skills" criterion, and what Claude builds topic ideas on |

The rest can wait in **Settings**: your name, university, department and supervisor (titles, reports and the wording of
the rules), where you want to go next, currency, regions, the thesis budget (with none, cost is not checked), and a
contact email (sent only to OpenAlex and Crossref, which answer faster when a request carries one).

A new database starts with the app's vocabulary (the topic map for your field, the lenses and their starter
items, the seven criteria with rubrics, the feasibility checks and default settings) and **none** of anyone's
records: no topics, papers, searches, scores or decisions.

**Fields available:** epidemiology and health (disease map: severity x body system, animal or human health),
microbiology and molecular biology, biotechnology and biochemistry, and zoology, botany and ecology. Field packs
live in `thesis_studio/research/packs/`; the README there explains how to add one.

## Connect Claude Desktop (MCP)

Prevalens includes an MCP server, so a chat in [Claude Desktop](https://claude.ai/download) can read and write
the same database. With the app installed, run once:

```bash
.venv\Scripts\python.exe register_mcp.py      # Windows
.venv/bin/python3 register_mcp.py             # macOS, Linux
```

It finds Claude Desktop's `claude_desktop_config.json` (Windows: `%APPDATA%\Claude\`, or the Microsoft Store
app's folder; macOS: `~/Library/Application Support/Claude/`; Linux: `~/.config/Claude/`), saves a copy of it in
your backups folder, and adds one entry, `thesis-studio`, keeping every other server. Then **quit Claude
Desktop completely and open it again**. `--dry-run` shows the change without writing, `--remove` takes it out,
and `--config PATH` points it at a config file it did not find. If you prefer to edit the file yourself, the
entry is:

```json
{
  "mcpServers": {
    "thesis-studio": {
      "command": "/full/path/to/prevalens/.venv/bin/python3",
      "args": ["/full/path/to/prevalens/thesis_studio_mcp.py"]
    }
  }
}
```

A good first message: *"Use thesis-studio: call get_status and get_settings, then help me check the first
cells of my topic map."* The server gives Claude the method on connection, worded from your profile.

**What Claude can do** (48 tools): read the status, settings and history; record decisions and read the decision log; check map cells and lens items with a
reason; add papers (de-duplicated by DOI and PMID) and link them as evidence; log every search, including
disconfirmation searches; search Europe PMC, PubMed, Crossref and OpenAlex at once (`search_literature`) and
compare them for a novelty check (`check_novelty`); add topics anchored on a promising cell or lens item; frame
the research question, check the design and calculate the sample size; extract and appraise papers; cost a
topic; set feasibility checks with a justification; propose scores with a rubric step, a justification and a
supporting paper; run the ranking and the sensitivity analysis.

**What Claude cannot do:** change weights, rubrics, gate rules, the budget or your profile; score your interest;
review its own scores or overwrite one you reviewed; shortlist or choose a topic; set a paper's overall risk of
bias; delete anything. Everything it writes appears in the app at once, and every change is kept in the change log
(on each topic's History tab), with the tool and source.

## A tour of the pages

The look is "Still water": pale aqua glass in light mode, deep water in dark mode (Settings > Theme, or follow
your system). The sidebar folds down to icons with the button at its foot or **Ctrl+B**, and remembers your choice.

| Page | What you do there |
|---|---|
| **Overview** | Your next step, counts, map progress, leading topics, what needs your review, deadlines, recent activity |
| **Plan** | The phases of topic work; status, dates, work and output |
| **Topic map** | Your field's grid (for health: severity x body system). Each cell: status (to verify, verified, promising, dropped) with a reason, evidence notes, papers, topics and searches |
| **Topic lenses** | Seven more ways into a topic: causes and risks, groups at risk, health system, data sources, methods, cost and economics, priority lists and policy. Check items with papers or other sources (plans, datasets, reports), and **build a topic idea** from items in different lenses |
| **Papers** | Library with full-text search and a tab for staged (unread) search results; import BibTeX, RIS or PubMed MEDLINE; export BibTeX or RIS for Zotero; attach PDFs; record stated gaps, study details and a quality appraisal (JBI, QUADAS-2, RoB 2) |
| **Search log** | Every search with tool, query, hits and relevant results; disconfirmation searches flagged |
| **Evidence map** | Extracted papers in a grid (any two of organism, host, region, design, period, risk of bias...), with empty cells as candidate gaps |
| **Topics** and the **topic page** | Cards with filters. Per topic: question and design with its check, sample size, cost (fixed or per sample) against the budget, feasibility checks, scores with rubrics and Claude's proposals to accept or reject, evidence, novelty checks, who's working on it (OpenAlex), outputs and funding, history |
| **Compare** | Up to five topics side by side; shortlist and finalist buttons |
| **Ranking** | The final three (safe, balanced, ambitious) with reasons, risks, cost, key papers and what would change the result; head-to-head comparison of finalists; saved rankings; printable for your supervisor |
| **Opportunities** | Funding, scholarships, conferences and calls with deadlines; secured funding raises a topic's budget ceiling |
| **Supervisor** | Meeting notes and your supervisor's publications |
| **Decisions** | Your decision log: what was settled, when and why, searchable. Record and correct decisions here; the research chat records them too (`add_decision`) and reads them (`list_decisions`) before suggesting something already settled |
| **Settings** | Profile, weights (proposal or approved), budget and cost bands, criteria and rubrics, feasibility checks, ranking settings, contact email, theme |
| Anywhere | **Ctrl+K**: a code (T-004, P-0012, GI-I) jumps straight there; words search topics, papers and cells |

## How the ranking works

1. **Gate.** Only topics that pass every feasibility check, have every weighted criterion scored, meet the minimum
   scores (interest and publishability at least 2) and have a framed question whose study design can answer that
   type of question are ranked. This method check judges only your menu choices. It rejects keyboard mash such as
   "asdf", but it cannot tell whether your wording makes sense; your supervisor can. "Unknown" is never a pass,
   and with no budget set cost is shown as not checked. A topic still missing something is shown as
   *provisional* with its score range.
2. **Weighted score** out of 100, from 0-5 scores and the weights in Settings (seven criteria: novelty,
   publishability, supervisor fit, further study and career fit, uses your skills, your interest, impact).
3. **Confidence:** how far a score can be trusted, from its papers if it has any (systematic review 2 points,
   review or primary study 1, preprint 0.5, grey literature 0.3; older than 5 years x 0.6; moderate risk of bias
   x 0.8, high x 0.5), your review, and for novelty a logged disconfirmation search. A novelty score far from the OpenAlex novelty signal drops a level.
   Without papers only your own interest score can be high.
   A search that finds nothing gives no signal ("No score yet"): it may only be a misspelled query.
4. **Robustness.** 10,000 runs vary every weight by up to 30% and every score by its confidence; topics are
   ordered by their chance of staying in the top three.
5. **Tipping points.** The single weight or score change that would move a topic in or out of the top three.
6. **Finalists** (up to 8, all scores reviewed by you) are compared in pairs; your judgement counts 40%.
7. **The final three:** safe, balanced and ambitious, from different map cells and organisms where possible;
   when two overlap, the report says so.

## Where your data lives

A fresh install keeps everything in your user-data folder, never inside the app's folder:

| System | Folder |
|---|---|
| Windows | `%APPDATA%\Prevalens` |
| macOS | `~/Library/Application Support/Prevalens` |
| Linux | `$XDG_DATA_HOME/Prevalens` (usually `~/.local/share/Prevalens`) |

Inside it: `thesis_studio.db` (the database), `backups/`, `exports/`, `papers/` (attached PDFs), `logs/` and
`cache/` (literature searches, safe to delete).

Environment variables override the locations: `THESIS_STUDIO_DATA` (the whole folder), `THESIS_STUDIO_DB`,
`THESIS_STUDIO_BACKUPS`, `THESIS_STUDIO_EXPORTS`, `THESIS_STUDIO_PAPERS`. Set `THESIS_STUDIO_DATA` to a practice
folder to try things without touching your real database.

*Older installations:* if the app folder already holds `data/thesis_studio.db` (installations from before
version 0.10), Prevalens keeps using it there, and keeps updating that installation's legacy "Thesis Hub" files.
Nothing is moved.

Other optional settings: `PREVALENS_CONTACT_EMAIL` (contact email for OpenAlex and Crossref when none is saved in
Settings), `THESIS_STUDIO_NCBI_EMAIL` and `NCBI_API_KEY` (PubMed), `THESIS_STUDIO_CROSSREF_EMAIL`,
`THESIS_STUDIO_LIT_CACHE` (another cache folder). No API key is needed for any source.

## Backups and restore

Before every schema upgrade the app backs up the database. The **daily backup routine** (`backup_routine.py`):

1. copies the database into `backups/` (one per day) and checks the copy (SQLite integrity check, row counts);
2. thins old copies: daily for 14 days, weekly for 8 weeks, monthly for a year (manual and pre-upgrade backups
   are never deleted);
3. optionally writes the whole database as readable JSON into a local clone of a **private** git repository,
   commits it and pushes, so your data survives the loss of this computer.

Windows: `setup.bat` registers it in Task Scheduler at 21:00 (or the next start). To change it:

```powershell
powershell -ExecutionPolicy Bypass -File register_backup_task.ps1 -Time 13:30
powershell -ExecutionPolicy Bypass -File register_backup_task.ps1 -RepoUrl https://github.com/<you>/<private-repo>.git
powershell -ExecutionPolicy Bypass -File register_backup_task.ps1 -Remove
```

macOS and Linux: add a cron line (`crontab -e`), for example
`0 21 * * * cd /path/to/prevalens && .venv/bin/python3 backup_routine.py`. For off-site copies, clone your private
repository into the `backups/offsite` folder of your data folder.

`python -m thesis_studio backup-status` shows how the last run went, step by step. To restore (close
Prevalens and quit Claude Desktop first; the current database is backed up before anything is replaced):

```bash
.venv/bin/python3 -m thesis_studio restore <data folder>/backups/auto-2026-01-31.db --yes
.venv/bin/python3 -m thesis_studio restore path/to/thesis_studio_data.json --yes     # from the off-site snapshot
```

(On Windows use `.venv\Scripts\python.exe`.) Other commands: `python -m thesis_studio status | export | backup |
backup --routine | backup-status | history`.

## Privacy

- Everything stays on your computer. The app's backend listens on 127.0.0.1 only and needs a fresh key from
  the window on every launch.
- The app contacts only the literature sources you search (Europe PMC, PubMed, Crossref, OpenAlex), with your
  query and, if you gave one, your contact email.
- With Claude Desktop connected, what Claude reads from the database is sent to Anthropic as part of your chat,
  like anything else you share in a chat.
- Off-site backups go only to a repository you choose. Keep it private.

## Development

```bash
.venv/bin/python3 -m pytest                       # or .venv\Scripts\python.exe -m pytest
cd desktop && npm run typecheck && npm run build
```

Live-reloading pages: run the backend on a practice folder and the Vite dev server together, then open
http://localhost:5173/?token=dev:

```bash
THESIS_STUDIO_DATA=/tmp/prevalens-practice .venv/bin/python3 -m thesis_studio.server --port 8765 --dev-token dev --no-static
cd desktop && npm run dev
```

How it fits together:

```
Electron window (desktop/electron/main.cjs)
  starts -> Python backend (python -m thesis_studio.server) on 127.0.0.1 with a fresh key
  shows  -> React pages (desktop/src, built into desktop/dist)
            -> JSON API (thesis_studio/api.py) -> services -> SQLite
Claude Desktop -> thesis_studio_mcp.py -> MCP server (thesis_studio/mcp_server.py) -> the same services
```

| Path | What |
|---|---|
| `thesis_studio/db/migrations/` | The schema, as numbered SQL migrations |
| `thesis_studio/services/` | The only code that writes to the database; every write goes to the change log |
| `thesis_studio/ranking/` | The ranking engine: pure functions (confidence, simulation, tipping points, AHP, portfolio, novelty) |
| `thesis_studio/research/` | Field packs, countries, study designs, sample size, appraisal tools, evidence map |
| `thesis_studio/literature/`, `gapmetrics/` | Literature sources and OpenAlex counts |
| `thesis_studio/api.py`, `server.py` | The backend the window talks to |
| `thesis_studio/mcp_server.py` | The MCP server |
| `thesis_studio/dataio/` | Backups, exports, restore, and the legacy Thesis Hub import |
| `desktop/` | The Electron window and the React pages |
| `tests/` | The test suite |

The design notes are in [DESIGN.md](DESIGN.md), and how to contribute in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Prevalens is a research aid: it does not replace your supervisor's judgement, your
institution's rules or ethics review.
