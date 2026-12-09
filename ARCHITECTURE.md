# Project Mnemosyne v2 — Architecture & Codebase Map

> **“Mnemosyne — The Greek goddess of memory, fitting for a system designed to maintain longitudinal memory of personal behavior over time.”**

This document serves as the canonical architectural map of **Project Mnemosyne v2**. It is designed for engineers, contributors, and curious explorers navigating the codebase for the first time. It details how the system is structured, where specific logic resides, how data flows through the application, and the exact protocols to follow when extending or modifying features.

---

## 🏛️ 1. High-Level System Architecture

Mnemosyne is built on a **local-first, zero-latency reactive architecture**. It replaces heavy cloud database engines and fragile spreadsheet array formulas with a lightweight Python backend, an in-memory Pandas data engine, atomic flat-file persistence, and a decoupled asynchronous background task pipeline.

```mermaid
flowchart TD
    subgraph Client ["Client Browser (Desktop HAL / Mobile Titan)"]
        UI["Vanilla ES6 UI (script.js)"]
        VIM["Vim Modal Controller (NORMAL / INSERT / VISUAL)"]
        AUTO["Fixed Viewport-Aware Autocomplete"]
        HOVER["Frosted Glass Tooltip Engine"]
        SETTINGS_UI["Settings & Data Modal (⚙️)"]
    end

    subgraph Server ["FastAPI Web Server (localhost:8050)"]
        ROUTER["FastAPI Router (app.py)"]
        ENGINE["DataEngine (In-Memory DataFrame + Thread Lock)"]
        SEEDER["Cold-Start Seeder (ensure_data_initialized)"]
        GIT_WORKER["GitAutoSaver (Debounced Thread Worker)"]
        HEATMAP_WORKER["HeatmapGenerator (2s Debounced Seaborn Thread)"]
        OBSIDIAN_SYNC["Obsidian Vault Sync Bridge"]
    end

    subgraph SeedTemplates ["defaults/ (Tracked in Git)"]
        SAMPLE_CSV[("time_logs.sample.csv (30-day student log)")]
        SAMPLE_HL[("headlines.sample.json")]
        SAMPLE_TAGS[("tags_default.json")]
        SAMPLE_TT[("timetable_template.sample.json")]
        SAMPLE_CFG[("config.sample.json")]
    end

    subgraph LocalData ["data/ (GITIGNORED Private Storage)"]
        CSV[("time_logs.csv (6-Column Flat Schema)")]
        TAGS[("tags_custom.json (Custom Tag Mappings)")]
        HEADLINES[("headlines.json (Daily Micro-Logs)")]
        TIMETABLE[("timetable_template.json (Class Templates)")]
        TARGETS[("course_targets.json (Weekly Goals)")]
        CONFIG[("config.json (Vault Path & Toggles)")]
    end

    subgraph External ["External Integrations (Optional)"]
        OBSIDIAN[("Obsidian Daily Journals (07_Journals/*.md)")]
        REMOTE[("GitHub Remote (origin/main)")]
    end

    UI -->|"Async JSON POST onblur / batch"| ROUTER
    SETTINGS_UI -->|"GET/POST /api/settings"| ROUTER
    VIM --> UI
    AUTO --> UI
    HOVER --> UI

    SEEDER -.->|"Auto-seed if data/ is empty"| LocalData
    SeedTemplates -.->|"Copy on first boot"| SEEDER

    ROUTER --> ENGINE
    ENGINE -->|"Atomic os.replace (.tmp -> .csv)"| CSV
    ENGINE -->|"Trigger Non-Blocking Sync"| GIT_WORKER
    ENGINE -->|"Trigger Heatmap Invalidation"| HEATMAP_WORKER
    ROUTER -->|"POST /api/export/obsidian"| OBSIDIAN_SYNC

    GIT_WORKER -->|"Subprocess git push (if enabled)"| REMOTE
    HEATMAP_WORKER -->|"Matplotlib / Seaborn Render"| UI
    OBSIDIAN_SYNC -->|"Inject callout & check habit (if enabled)"| OBSIDIAN
    CSV -->|"Initial Load on Startup"| ENGINE
    TAGS --> ENGINE
    CONFIG --> ROUTER
```

---

## 📂 2. Repository Directory & File Map

```
Mnemosyne/
├── app.py                      # FastAPI core, DataEngine, atomic upsert, analytics, categories & diagnostics API
├── desktop.py                  # Zero-terminal native desktop window wrapper (pywebview + in-process Uvicorn)
├── mnemosyne.spec              # PyInstaller --onedir build spec (Windows, macOS, Linux)
├── setup.py                    # Interactive CLI installer & plugin selector (python setup.py / ./run.sh setup)
├── run.py                      # Multi-platform launcher (--desktop, -o/--open, port/host bindings, --reload)
├── run.bat                     # Windows Explorer one-click launcher
├── run_silent.vbs              # Windows zero-terminal silent launcher (pythonw.exe run.py --desktop)
├── run.sh                      # Linux / macOS launcher (desktop, status, stop, setup subcommands)
├── migrate.py                  # One-off data migration utility from legacy wide Sheets CSV format
├── requirements.txt            # Core Python dependencies (FastAPI, Uvicorn, Pandas, Seaborn, Matplotlib, etc.)
├── requirements-desktop.txt    # Desktop & packaging dependencies (pywebview, pyinstaller)
├── test_app.py                 # Automated test suite (36 unit tests covering API, plugins & Phase 4/5)
├── ARCHITECTURE.md             # This document — the architectural reference manual
├── README.md                   # User-facing manual, quickstart, installation, and release history
│
├── plugins/                    # 7-Plugin modular architecture & private local extensions
│   ├── base.py                 # BasePlugin abstract class & lifecycle interface
│   ├── manager.py              # PluginManager discovery, registration, toggle & settings engine
│   ├── README.md               # Plugin authoring guide & personal extensions documentation
│   ├── academic_hub/           # Coursework pacing & target allocations
│   ├── calendar_horizons/      # Month & Year-at-a-Glance (YAAG) calendar views
│   ├── circadian_sleep/        # Sleep Regularity Index (SRI) & chronotype lab
│   ├── gdrive_backup/          # Cloud & Local Backup (zip snapshots & local/GDrive mirror)
│   ├── git_sync/               # Git Repository Auto-Sync (debounced data/ push)
│   ├── obsidian_sync/          # Obsidian daily note & checklist sync
│   ├── tag_macros/             # Shorthand text expansion & deterministic auto-tagging
│   └── timetable_sync/         # Universal Timetable & Calendar Ingestion (.ics)
│
├── defaults/                   # [COMMITTED] Cold-start seed templates & realistic sample student data
│   ├── categories.sample.json  # Default category metadata (-2..9)
│   ├── time_logs.sample.csv    # 30-day realistic sample student log (1,440 blocks)
│   ├── headlines.sample.json   # 30-day narrative daily headlines
│   ├── tags_default.json       # Starter hashtags & categories
│   ├── timetable_template.sample.json # Weekly course timetable template
│   ├── course_targets.sample.json     # Pacing targets (hours/week)
│   └── config.sample.json      # Default settings template
│
├── data/                       # [GITIGNORED / OS AppData in frozen builds] Private runtime database
│   ├── time_logs.csv           # Active user longitudinal dataset (flat 6-column schema, atomic writes)
│   ├── categories.json         # Active user canonical & custom categories
│   ├── headlines.json          # Active user daily narrative headlines
│   ├── tags_custom.json        # Active user custom hashtag mappings
│   ├── timetable_template.json # Active user weekly timetable schedule
│   ├── course_targets.json     # Active user semester coursework targets
│   ├── config.json             # Active user settings & plugin toggles
│   ├── heatmap.png             # Programmatically generated longitudinal Seaborn heatmap cache
│   └── backups/                # Pre-reset and pre-import CSV backups
│
└── static/                     # Frontend web application assets (PWA enabled)
    ├── index.html              # Semantic HTML5 DOM: 3-zone dock, workspace panes, modals & header controls
    ├── style.css               # Tokyo Night Dark tokens, 6 themes, glassmorphism, responsive rules
    ├── script.js               # ES6+ frontend controller, state machine, Vim engine, tooltips, settings
    ├── dock.js                 # 3-Zone Split-Dock & collapsible sidebar layout controller
    ├── palette.js              # Command Palette (Ctrl+K) fuzzy search & action registry
    ├── timetable.js            # Timetable template builder & .ics import controller
    ├── sw.js                   # Service Worker providing PWA offline asset caching
    ├── manifest.json           # Web App Manifest for mobile installation on Android / iOS
    ├── icon-192.png            # Application launcher icon (standard)
    └── icon-512.png            # Application launcher icon (high-resolution)
```

### Frozen-Mode Path Resolution (`app.py` & `desktop.py`)
When packaged with PyInstaller (`mnemosyne.spec`, `--onedir`), `app.py` separates read-only bundled assets from persistent writable user data:
- **`BUNDLE_DIR` (`get_bundle_dir()`):** Resolves to `sys._MEIPASS` when `getattr(sys, "frozen", False)` is true, or the repository root in dev mode. Serves `static/`, `defaults/`, and `plugins/`.
- **`DATA_DIR` (`get_default_data_dir()`):** Resolves in priority order:
  1. `MNEMOSYNE_DATA_DIR` environment variable (if set).
  2. `BUNDLE_DIR/data` when running from source (dev mode).
  3. Standard OS AppData directories when frozen:
     - Windows: `%LOCALAPPDATA%\Mnemosyne\data`
     - macOS: `~/Library/Application Support/Mnemosyne/data`
     - Linux: `$XDG_DATA_HOME/mnemosyne/data` (defaulting to `~/.local/share/mnemosyne/data`)
- **`HEATMAP_PATH`:** Stored inside writable `DATA_DIR/heatmap.png` and served via `/api/heatmap` (and `/static/heatmap.png`), avoiding `PermissionError` inside read-only app bundles.

---

## 🧠 3. Backend Anatomy (`app.py` Guide)

[`app.py`](file:///C:/MyData/MyFiles/Programming/Projects/Mnemosyne/app.py) is the central orchestration hub of Mnemosyne. To make navigation intuitive, it is divided into **8 functional zones**:

### Zone Breakdown & Line Navigation

| Zone | Line Range | Purpose & Core Components |
|:---:|:---:|:---|
| **Zone 1: Taxonomy & Constants** | `L39 – L462` | Canonical categories (`-2` to `9`), default hex colors, runtime paths (`CSV_PATH`, `HEADLINES_FILE`, etc.), standard 48-block time labels (`0000 - 0030` to `2330 - 0000`), hashtag dictionary, and cold-start seeder (`ensure_data_initialized()`). |
| **Zone 2: Persistence Helpers** | `L463 – L630` | Flat file I/O helpers: `load_custom_tags()`, `save_custom_tags()`, `load_headlines()`, `save_headlines()`, `load_timetable_template()`, `save_timetable_template()`, `get_ghost_entries_for_date()`, `load_course_targets()`, `save_course_targets()`, and `parse_entry()`. |
| **Zone 3: The DataEngine** | `L631 – L1777` | **The Core Brain:** In-memory Pandas DataFrame wrapper protected by an `asyncio.Lock`. Handles atomic single/multi-block upserts, dynamic rolling horizon queries, category time aggregations, coursework pacing, circular sleep calculations, and extended focus analytics. |
| **Zone 4: Git AutoSaver** | `L1778 – L1900` | Debounced background worker (`GitAutoSaver`) targeting isolated private `data/` repo. Accumulates write events, waits for a 5.0-second typing idle window, then executes non-blocking `git add -A`, `git commit`, and `git push origin main` with `GIT_TERMINAL_PROMPT=0` and 30s timeout deadlock protection. |
| **Zone 5: Heatmap Generator** | `L1901 – L2264` | Dedicated `HeatmapGenerator` class. Renders a continuous 48-column Seaborn heatmap image across customizable date ranges (`7d`, `14d`, `30d`, `90d`, `All Time`) using 7 curated color palettes with category isolation. |
| **Zone 6: Request Models** | `L2265 – L2306` | Pydantic data schemas validating incoming client payloads (`BlockUpdate`, `BatchUpdateRequest`, `TagEditRequest`, `PluginToggleRequest`, etc.). |
| **Zone 7: Plugin Engine & Extensions** | `plugins/` | Modular plugin architecture managed by `PluginManager`. Supports first-party and private personal plugins (`plugins/personal_*.py` / `plugins/custom/`), lifecycle hooks (`register`, `on_block_save`, `on_shutdown`), and in-app plugin manager. Ships with `obsidian_sync` as the flagship plugin. |
| **Zone 8: REST API Routes** | `L2350 – L2900` | FastAPI endpoints routing HTTP requests to `DataEngine`, `HeatmapGenerator`, plugin API (`/api/plugins`), settings API (`/api/settings`), backup exporter (`/api/export/backup`), and release lore (`/api/system/releases`). |

---

## 🎨 4. Frontend Anatomy (`static/` Guide)

The client application is intentionally written in **Vanilla ES6+, Semantic HTML5, and CSS3** without frontend framework overhead (React/Vue/Webpack). This guarantees instant load times, zero build steps, and maximum longevity.

### 1. `static/index.html` — Layout & DOM Structure
Organized into 3 main functional tiers:
1. **App Header (`.app-header`):** Brand logo, release badge (`#btn-open-about`), day navigation (`Yesterday`, `Today`, `Now`, `Next Day`), quick tools (Wallpaper, Tag Directory, Timetable, Obsidian Sync, Vim Mode indicator, Save/Git status pills).
2. **Main Split Layout (`.app-layout`):**
   * **Left Column (`.timeline-column`):** The active day's 48-block vertical timeline, daily headline banner, and quick-tap frequent tags strip.
   * **Right Column (`.workspace-column`):** The 4-Pane tabbed interface:
     * **Pane 1: Weekly Grid (`#pane-weekly`):** 48-block spreadsheet view with 4 horizon modes (`Today+6`, `Sun–Sat`, `7 Days`, `3 Days`).
     * **Pane 2: Heatmap (`#pane-heatmap`):** Longitudinal Seaborn visualization with timeframe switcher, palette picker, and category filter.
     * **Pane 3: Last Week (`#pane-lastweek`):** Side-by-side comparison between today and 7 days ago with one-click cloning.
     * **Pane 4: Analytics & Breakdown (`#pane-stats`):** Deep work ratios, Sleep Regularity Index (SRI), Day-of-Week Focus Rhythm, Diurnal Quadrants, Coursework Pacing, Chronobiology circadian metrics, and Markdown Exporter.
3. **Modals & Overlays:**
   * `#analytics-modal`: Longitudinal search, filter analytics, and Find & Replace.
   * `#tag-directory-modal`: Category folders, custom tag badges, and batch tag creator.
   * `#timetable-modal`: Recurring class slots manager with one-click course quick-add buttons.
   * `#course-targets-modal`: Weekly target hours per course allocator.
   * `#about-modal`: Release history, Muse codenames, and version lore.
   * `#shortcuts-modal`: Keyboard shortcuts cheat-sheet and guided onboarding tutorial.
   * `#wallpaper-modal`: Custom background upload and frosted glass sliders.

### 2. `static/style.css` — Token System & Glassmorphism
* **CSS Custom Properties (Tokens):** Centrally defined colors (`--bg-primary`, `--bg-surface`, `--accent-blue`, `--accent-orange`, etc.) at the `:root`.
* **Themes Engine:** 6 switchable UI themes via `[data-theme="..."]`:
  1. `tokyo-night` (Default dark blue/slate)
  2. `ayu-dark` (Lighter high-contrast)
  3. `abyss` (Deep navy/midnight blue)
  4. `black-ocean` (True pitch black OLED)
  5. `github-dark` (Standard GitHub dark)
  6. `catppuccin` (Pastel mocha)
* **Glassmorphism Pipeline:** Applies dynamic CSS filters (`backdrop-filter: blur(...)`) when user wallpapers are activated.
* **Compaction Rules:** Responsive breakpoints at `<= 1550px`, `<= 1200px`, and `<= 768px` ensuring headers, save pills, and git indicators remain visible without horizontal clipping.

### 3. `static/script.js` — State Machine & Event Dispatcher
The client controller follows an event-driven architecture structured as follows:

| Section | Line Range | Responsibilities |
|:---|:---:|:---|
| **Global State** | `L146 – L189` | Variables: `currentDate`, `dayBlocks`, `selectedBlockIndices`, `currentTheme`, `vimModeEnabled`, `vimMode`, `vimYankBuffer`, etc. |
| **DOM Bindings** | `L190 – L346` | Cached references to buttons, modals, input fields, and status indicators. |
| **Autocomplete Engine** | `L1135 – L1399` | Viewport-aware floating dropdown using fixed coordinates, bounding-rect collision detection, 30-day recency filter, and auto upward-flipping. |
| **Weekly Grid Renderer** | `L1445 – L1710` | 48-block matrix table supporting dynamic rolling windows (`Today - Today+6`), inline cell editing, and ghost block infill. |
| **Heatmap Controller** | `L1724 – L1890` | Image caching, debounced refresh triggers, palette switcher, and hover coordinate translation. |
| **Stats & Analytics** | `L2025 – L2150` | Aggregation displays, Markdown recap generator, and category time allocation bars. |
| **Vim Modal Controller** | `L3922 – L4065` | Power-user keyboard machine managing `NORMAL`, `INSERT`, and `VISUAL` states (`j`/`k`, `h`/`l`, `V`, `yy`, `p`, `x`, `:w`). |
| **Extended Analytics & Tooltips** | `L4068 – L4285` | SRI score rendering, Day-of-Week bar charts, Diurnal quadrant progress bars, and scientific hover tooltips. |

---

## 🔒 5. Data Invariants & Fault-Proofing Rules

To ensure Project Mnemosyne remains robust and dependable over years of daily logging, the codebase enforces several strict data invariants:

### 1. The 48-Block Day Contract
* A day is partitioned into **exactly 48 half-hour blocks** indexed `0` to `47`.
* Block `0` is strictly `0000 - 0030`; Block `47` is strictly `2330 - 0000`.
* The database **never** stores arbitrary timestamps or fractional intervals. Every event maps cleanly to one or more discrete 30-minute blocks.

### 2. Single Source of Truth: `time_logs.csv`
* Data is stored in a clean, human-auditable flat CSV format using 6 columns:
  $$\text{date, block\_index, time\_label, entry, primary\_category\_code, all\_tags\_array}$$
* `QUOTE_MINIMAL` is strictly enforced so that user entries containing commas or special characters never corrupt row or column boundaries.
* Nested quotes are prevented by storing `all_tags_array` as a clean semicolon-delimited string (e.g. `csd1001;study`).

### 3. Atomic Write Pattern (Crash Proofing)
Write operations never overwrite the live `time_logs.csv` directly in-place:
1. The updated DataFrame is written to a temporary sibling file (`time_logs.csv.tmp`).
2. The operating system flushes and syncs buffers to physical disk.
3. The temporary file is atomically swapped into place using `os.replace()`.
4. If a process crash or power loss occurs mid-write, the existing `time_logs.csv` remains completely uncorrupted.

### 4. Non-Blocking Debounced Concurrency
* **FastAPI Request Thread:** Handles HTTP requests and disk writes in milliseconds, returning `200 OK` immediately.
* **Debounced Background Workers:** Network-bound or CPU-heavy tasks (Git auto-push, Seaborn image rendering) are decoupled behind thread-safe debouncers. Typing rapid keystrokes will never freeze the UI or spawn redundant subprocesses.

---

## 🧭 6. "Where Do I Add Code?" Contributor Playbook

When adding or modifying features, use this quick reference to know exactly which files to edit:

### Scenario A: Adding a New Canonical Category or Built-In Tag
1. **Backend (`app.py`):**
   * Go to `Zone 1` (`~L40-L120`): Add your category code, name, and default hex color to `CATEGORY_METADATA`.
   * Add common built-in hashtags to `CATEGORY_TAGS_MAP`.
2. **Frontend (`static/script.js`):**
   * Update `DEFAULT_CATEGORY_COLORS` (`~L10-L24`) with the new code and fallback color.
3. **Tests (`test_app.py`):**
   * Add a test case asserting that the new category resolves properly in `test_category_resolutions`.

### Scenario B: Adding a New Metric to the Analytics Dashboard
1. **Backend (`app.py`):**
   * In `DataEngine.get_extended_stats()` (`~L1470-L1680`), calculate your new metric from `scoped_df` or `self.df`.
   * Add the metric key to the returned dictionary.
2. **Frontend HTML (`static/index.html`):**
   * Under `#pane-stats`, add a `.metric-card` or section with an `id` and descriptive `data-tooltip`.
3. **Frontend JS (`static/script.js`):**
   * In `renderExtendedStats()` (`~L4095-L4190`), grab the element and set its text content.
4. **Tests (`test_app.py`):**
   * Add an assertion verifying the new key in `test_extended_stats_endpoint`.

### Scenario C: Adding a New REST API Endpoint
1. **Backend (`app.py`):**
   * In `Zone 6` (`~L2150`), define a Pydantic model if the endpoint accepts a JSON body.
   * In `Zone 8` (`~L2700`), add the route `@app.get(...)` or `@app.post(...)`.
   * Call the appropriate helper or `DataEngine` method.
2. **Frontend JS (`static/script.js`):**
   * Add an async fetch call in the relevant controller.
3. **Tests (`test_app.py`):**
   * Add a test function using FastAPI's `TestClient` verifying HTTP status and response payload.

### Scenario D: Adding a New Vim Command or Keyboard Shortcut
1. **Frontend JS (`static/script.js`):**
   * In `initVimNavigation()` (`~L3944-L4065`), handle the key inside the `keydown` listener checking `vimMode === 'NORMAL'` or `VISUAL`.
   * In `initEvents()` (`~L2260`), add any global hotkey bindings.
2. **Frontend HTML (`static/index.html`):**
   * Add the key combination to the Keyboard Shortcuts table in `#shortcuts-modal`.
3. **Documentation:**
   * Update the hotkeys table in `README.md` and Obsidian `Project Mnemosyne v2.md`.

### Scenario E: Adding a New Workspace Pane or Modal
1. **Frontend HTML (`static/index.html`):**
   * Add a tab button in `.workspace-tabs` with `data-pane="pane-<name>"`.
   * Add the pane container `<div class="workspace-pane" id="pane-<name>">`.
   * If creating a modal, add `<div id="<name>-modal" class="modal-backdrop hidden">`.
2. **Frontend CSS (`static/style.css`):**
   * Style the pane layout or modal card.
3. **Frontend JS (`static/script.js`):**
   * Add an initializer function `init<Name>()`, register close/cancel listeners, and call it inside `init()`.

---

## 🚀 7. Roadmap to Public Release & Open Sourcing

Before publishing this repository publicly on GitHub or deploying as a standalone app, the following steps should be completed:

1. **Environment Configuration (`.env`):**
   * Move local machine paths (such as `OBSIDIAN_VAULT_DIR`) into optional environment variables (`MNEMOSYNE_VAULT_PATH`) with sensible defaults, rather than fixed Windows paths.
2. **Sample Data Separation:**
   * Provide a clean `time_logs.sample.csv` with anonymized test blocks.
   * Add personal `time_logs.csv` and `07_Journals` paths to `.gitignore` so personal journal entries are never committed to a public repository.
3. **Continuous Integration (GitHub Actions):**
   * Add `.github/workflows/test.yml` to automatically run `python -m unittest test_app.py` on every push and pull request across Linux, macOS, and Windows runners.
4. **Containerization (Docker):**
   * Create a lightweight `Dockerfile` and `docker-compose.yml` to allow one-command deployment on self-hosted home servers (Unraid, TrueNAS, Raspberry Pi).

