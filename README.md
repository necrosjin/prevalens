# Prevalens

Prevalens compares your thesis topic ideas and records why you chose one and not the others, with the papers behind it.

[![The Compare page. Three topic ideas stand side by side with totals of 73.5, 72.0 and 50.5 out of 100. Under them, the novelty score of each topic: the number, the written reason, who gave it, and the papers.](docs/images/compare.png)](docs/example.md)

*Three topic ideas of an invented student. The papers are real. The second topic is only 1.5 points behind, but it needs
12 months and the student has 10.* **[Read the finished example](docs/example.md)**, or open
[the PDF the app made for the supervisor](docs/example-for-supervisor.pdf).

**Who it is for:** students who must choose a thesis or dissertation topic for a bachelor's, a master's or a PhD, and defend
the choice. It is a desktop app, free and open source, and it keeps your work in a file on your computer.

**What it does:**

- Puts up to three topics side by side, score by score.
- Asks for a written reason with every score, and shows who gave it: you, or Claude.
- Refuses a score from Claude that has no paper behind it. For your own scores, papers are optional.
- Compares the cost with your budget and the months needed with your finish date, if you give them.
- Says where each of the other topics lost, and where it was better.
- Saves the comparison as one page for your supervisor.

There is no ready-made installer yet. You need Python, Node.js and git, and a few commands in a terminal: see [Install](#install).

## How Claude connects, in simple words

An MCP server is a small program that lets an AI app, such as Claude Desktop (Claude's app for your computer), use another
program. The one in this app runs on your own computer. Claude and the app's pages use the same rules and the same data. When
Claude changes something, the open window shows it within a few seconds, and you can accept or reject each score Claude gives.
What Claude reads from the app is sent to Anthropic as part of your chat.

**Claude can:**

- search for papers, add them to your library and write each search in your search log;
- add topic ideas, record costs and decisions, and settle checks such as ethics or access to sources, with a reason;
- suggest a score from 0 to 5, with a reason, at least one paper, and the line of the scoring guide it matches;
- read your topics, scores, settings, history and past decisions;
- mark an idea as dropped, with a reason. You can bring it back.

**Claude cannot:**

- change how much each criterion counts, the scoring guide, the rules of the checks, your budget or your profile;
- score your interest in a topic;
- accept its own scores, or replace a score you gave or accepted;
- shortlist or choose a topic;
- delete a topic, a paper, a score or a decision.

These limits are in the app's code, not only in the instructions Claude gets. A call that breaks one is refused, or
kept only as a suggestion for you.

**An example.** Your topic has the code T-001 in the app. You write in Claude Desktop: *"Use thesis-studio. Look for papers that
already do my topic T-001, and suggest a novelty score."*

1. Claude searches. Each search appears in your **Search log**, with the words used and the number of results.
2. The papers Claude picks appear in **Papers**.
3. Claude suggests, for example, 3 out of 5, with a reason and the papers behind it. The app shows a short message, and the
   score is marked **Unreviewed**.
4. You read the reason and the papers, then accept or reject the score. It counts from the start, unless you reject it. If
   you had already accepted a score there, that one stays and the new one waits as a suggestion.

**Without Claude**, open a topic and press **Find papers**. The app searches the free paper databases you tick, with words
from the topic's title that you can change. Tick the papers that fit, and they go to **Papers** and to the topic. The app
does not read or judge them for you. The **Findings table** then puts the aim, method and findings of those papers side
by side: your own words where you saved some, otherwise sentences from the abstract, picked by simple rules (or by the
[offline model](#the-offline-model-optional), if you downloaded it) and marked.
You can also add papers by hand or import a list from Zotero or PubMed (BibTeX, RIS or PubMed files), count published work
in OpenAlex, write topics and costs, score them, compare them and save the page for your supervisor.

To set it up, see [Connect Claude Desktop](#connect-claude-desktop-mcp). If you build with MCP: the server is
[`thesis_studio/mcp_server.py`](thesis_studio/mcp_server.py), it has 48 tools and runs over stdio, and the limits above are
checked in [`thesis_studio/services/`](thesis_studio/services) and tested in [`tests/`](tests).

## Honest limits

- **It does not prove that a topic is new.** Its search log shows what was searched, when, and what came back.
- **Scores are judgements.** The app cannot check that a reason matches its paper. Read the paper yourself.
- **The method check and the sample size calculator work only for the four science fields** listed under
  [First run](#first-run). For "Another subject" the app says that your method is not checked. Ask your supervisor.
- **Paper search depends on your subject.** In our tests, one search per subject, it was good for computer science, fair for
  education and weak for history. Many books and older works are missing or have no abstract, so a search can miss them.
- **The time check trusts you.** It compares the months you say you need with the months left. It does not check your estimate.
- **It is tested on Windows 10 only.** The macOS and Linux scripts exist, but nobody has tested them yet.
- **No student outside the project has tested it yet.** If you try it, please
  [say what went wrong](https://github.com/necrosjin/prevalens/issues).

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

This is version 0.10.0. The app was called Thesis Studio before, which is why the Python package is `thesis_studio` and the
connector is `thesis-studio`. The name *Prevalens* joins *prevalence* and *lens*.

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

When you open a new installation, Prevalens asks five questions on one screen. You can change every answer later in
**Settings**, but the subject only until work is built on it:

| Question | Used for |
|---|---|
| Subject | One of the four science fields, with a topic map and seven topic lenses worded for it, or "Another subject", without them: you type its name |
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

**Fields available:**

| Your choice | What you get |
|---|---|
| Epidemiology and health (animal or human) | Everything on this page. The topic map is severity x body system |
| Microbiology and molecular biology | Everything on this page, with a map for the field |
| Biotechnology and biochemistry | Everything on this page, with a map for the field |
| Zoology, botany and ecology | Everything on this page, with a map for the field |
| **Another subject** (pick it from the list, or type its name) | Papers, search log, topics, scores, checks, Compare, Ranking and decisions. No topic map, topic lenses, evidence map, method check, sample size or study quality appraisal. The paper search uses OpenAlex and Crossref, not PubMed and Europe PMC |

Field packs live in `thesis_studio/research/packs/`; the [README there](thesis_studio/research/packs/README.md) explains how to
add one.

### The offline model (optional)

On the first start the app asks how you want to work: with Claude (it connects the Claude desktop app in one click), or
with a small offline model (a 1.6 GB download). You can also say "Not now" and use the app by hand. The model
fills blanks in the findings table: it reads an abstract on your computer and names the sentences that hold the aim, method
and findings, so the table always quotes the abstract. In our small test (48 English abstracts, 144 boxes) the word rules
alone got 98 boxes right, 12 wrong and left 34 blank; with the model it was 121, 18 and 5. Check what it picks.

The model also answers questions about the page you are on. Press **Ask AI** in the menu (the button says **Help** without
the model), or **How this page works** under a page title. Tabs have **How this tab works**, and sections a small **?**: each
has its own help and questions. You get what the page is for in short points, questions you can
ask with one click, and a box for your own question. The model reads that help and the page on your screen; nothing leaves your computer. In our test it
answered 39 of 40 questions from a help text. Of 95 questions that no help answers, such as "Can I undo this?", it said so
90 times, and the other 5 answers were taken from the help. Asked 33 questions about what was on real pages, it gave 30 good
answers and 3 with a wrong number, so check numbers on the page itself.

It needs 64-bit Windows, about 2.1 GB of disk space for the download and 3 GB of free memory while it
works, and takes about 10 to 15 seconds a paper on an ordinary laptop. You can add or remove it in **Settings > Offline model**. The model is
[MiniCPM5-2B](https://huggingface.co/openbmb/MiniCPM5-2B-GGUF) (Apache 2.0), run by
[llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT); both are pinned and checked before use. They are kept in
`%LOCALAPPDATA%\Prevalens\offline-model` (`THESIS_STUDIO_OFFLINE_MODEL` names another folder).

## Connect Claude Desktop (MCP)

Prevalens includes an MCP server, so a chat in [Claude Desktop](https://claude.ai/download) can read and write
the same database. Press **Connect Claude Desktop** in Settings (or choose Claude in the first-start question), then quit
Claude completely and open it again. The button runs this script, which you can also run yourself:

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

A good message to start with: *"Use thesis-studio: call get_status and get_settings, then help me write down my topic
ideas."* The server gives Claude the method on connection, worded from your profile.

**The 48 tools in short:** read the status, settings and history; record decisions and read the decision log; add papers
(de-duplicated by DOI and PMID) and link them as evidence; log every search, including searches for work that already does the
topic; search the paper databases at once (`search_literature`) and compare the results with a topic (`check_novelty`); add
topics and their costs; settle feasibility checks with a reason; propose scores; run the ranking and the sensitivity analysis.
For the four science fields also: check map cells and lens items with a reason, frame the research question, check the study
design, calculate the sample size, and extract and appraise papers. What Claude can and cannot do is listed
[near the top](#how-claude-connects-in-simple-words).

Every change is kept in the change log, with the tool that made it. A topic's changes are on its **History** tab.

## A tour of the pages

The look is "Still water": pale glass in light mode, deep water in dark mode, in one of six colours. The menu floats at
the top or the bottom, or sits at the left. Choose all three in Settings > Appearance. The menu folds down to icons with the button at its
end or **Ctrl+B**, and remembers your choice.

| Page | What you do there |
|---|---|
| **Overview** | Your next step, counts, leading topics, what needs your review, deadlines, recent activity |
| **Plan** | The phases of topic work; status, dates, work and output |
| **Topic map** (science fields) | Your field's grid (for health: severity x body system). Each cell: status (to verify, verified, promising, dropped) with a reason, evidence notes, papers, topics and searches |
| **Topic lenses** (science fields) | Seven more ways into a topic: causes and risks, groups at risk, health system, data sources, methods, cost and economics, priority lists and policy. Check items with papers or other sources (plans, datasets, reports), and **build a topic idea** from items in different lenses |
| **Papers** | Library with full-text search and a tab for staged (unread) search results; a findings table (aim, method, findings) for the library and for each topic, which can look up missing abstracts and fill blanks with the offline model; import BibTeX, RIS or PubMed MEDLINE; export BibTeX or RIS for Zotero; attach PDFs; record stated gaps. For the science fields also study details and a quality appraisal (JBI, QUADAS-2, RoB 2). **Fill from DOI** fills a paper's details and abstract from its DOI, with a link to a free copy when one exists. In **Find papers**, the **Google Scholar** button opens the search in your browser and writes it in the search log (the app cannot read Google Scholar). An empty box offers the abstract's own sentences: press **Tab** to take one. |
| **Search log** | Every search with tool, query, hits and relevant results; disconfirmation searches flagged |
| **Evidence map** (science fields) | Extracted papers in a grid (any two of organism, host, region, design, period, risk of bias...), with empty cells as candidate gaps |
| **Topics** and the **topic page** | Cards with filters. Per topic: **Find papers** (a search made from the title, in the databases you tick), the question, and for the science fields the design with its check and the sample size; cost (fixed or per sample) against the budget, feasibility checks, scores with rubrics and Claude's proposals to accept or reject, evidence, novelty checks, who's working on it (OpenAlex), outputs and funding, history |
| **Compare** | Up to three topics side by side. For every score: the reason and who gave it, with the papers if it has any. Under it, "Why not the others". Shortlist and finalist buttons, and **Export for supervisor**: one page to send or print to PDF |
| **Ranking** | The final three (safe, balanced and ambitious when four or more topics are finalists) with their strongest points, risks, cost, key papers and what would change the result; head-to-head comparison of finalists; saved rankings; printable for your supervisor |
| **Opportunities** | Funding, scholarships, conferences and calls with deadlines; secured funding raises a topic's budget ceiling |
| **Supervisor** | Meeting notes and your supervisor's publications |
| **Decisions** | Your decision log: what was settled, when and why, searchable. Record and correct decisions here; Claude records them too (`add_decision`) and reads them (`list_decisions`) before suggesting something already settled |
| **Settings** | Profile, weights (proposal or approved), budget and cost bands, criteria and rubrics, feasibility checks, ranking settings, contact email, offline model, theme colour and menu position |
| Anywhere | **Ask AI** (or **Help**) in the menu: what the page, tab or section is for in short points, and with the offline model answers to your questions. Long notes fold to three lines with **Show more**. **Ctrl+K**: a code (T-004, P-0012, GI-I) jumps straight there; words search topics, papers and cells |

## How the ranking works

1. **Gate.** Only topics that pass every feasibility check, have every weighted criterion scored, meet the minimum
   scores (interest and publishability at least 2) and, in the four science fields, have a framed question whose study
   design can answer that type of question are ranked.
   This method check judges only your menu choices. It rejects keyboard mash such as
   "asdf", but it cannot tell whether your wording makes sense; your supervisor can. "Unknown" is never a pass,
   and with no budget set cost is shown as not checked. A topic still missing something is shown as
   *provisional* with its score range.
2. **Weighted score** out of 100, from 0-5 scores and the weights in Settings (seven criteria: novelty,
   publishability, supervisor fit, further study and career fit, uses your skills, your interest, impact).
3. **Confidence:** how far a score can be trusted, from its papers if it has any (systematic review 2 points,
   review or primary study 1, preprint 0.5, grey literature 0.3; older than 5 years x 0.6; moderate risk of bias
   x 0.8, high x 0.5), your review, and for novelty a logged disconfirmation search. For the science
   fields, a novelty score far from the OpenAlex novelty signal drops a level.
   Without papers only your own interest score can be high.
   A search that finds nothing gives no signal ("No score yet"): it may only be a misspelled query.
4. **Robustness.** 10,000 runs vary every weight by up to 30% and every score by its confidence; topics are
   ordered by their chance of staying in the top three. With three ranked topics or fewer, they are ordered by their
   chance of coming first.
5. **Tipping points.** The single weight or score change that would move a topic in or out of the top three,
   or of first place with three ranked topics or fewer.
6. **Finalists** (up to 8, all scores reviewed by you) are compared in pairs; your judgement counts 40%.
7. **The final three:** safe, balanced and ambitious, from different map cells and organisms where possible;
   when two overlap, the report says so. With exactly three finalists nothing is chosen: all three are shown, highest
   combined score first.

## Where your data lives

A fresh install keeps everything in your user-data folder, never inside the app's folder:

| System | Folder |
|---|---|
| Windows | `%APPDATA%\Prevalens` |
| macOS | `~/Library/Application Support/Prevalens` |
| Linux | `$XDG_DATA_HOME/Prevalens` (usually `~/.local/share/Prevalens`) |

**Several projects.** Settings > Projects starts another project and opens it; the app restarts to switch. Each project has
its own database, backups, settings and subject. The first project stays in the folder above; each later one is in
`projects/<name>/` inside it, and `projects.json` lists them. Claude works on the project that was open when Claude started,
and the daily backup task covers the open project (every project is also backed up when it is opened).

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
- The app contacts only the paper databases it searches or counts in (OpenAlex and Crossref, and for the four science
  fields also Europe PMC and PubMed), with your query (or the DOI or title of a
  paper whose abstract you ask it to look up) and, if you gave one, your contact email.
- If you choose the offline model, it is downloaded once from Hugging Face and GitHub. After that it works without the
  internet, and no abstract leaves your computer.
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

The design notes, a record of past decisions, are in [DESIGN.md](DESIGN.md), and how to contribute in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Prevalens is a research aid: it does not replace your supervisor's judgement, your
institution's rules or ethics review.
