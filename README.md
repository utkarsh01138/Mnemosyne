# Nemo · Project Mnemosyne (`v2.7.0`)

> *“Mnemosyne — The Greek goddess of memory, fitting for a system designed to maintain longitudinal memory of personal behavior over time.”*

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-36%20Passed-success)](test_app.py)
[![Privacy](https://img.shields.io/badge/Privacy-100%25%20Local-purple)](data/)

**Nemo** (**Project Mnemosyne**) is a high-speed, local-first personal time-tracking desktop and web application designed to sustainably track 100% of daily time across 48 thirty-minute blocks. It pairs atomic flat-file CSV storage with a **3-Zone Split-Dock** workspace, a **VS Code-style Command Palette (`Ctrl+K`)**, **Custom Categories**, a **7-Plugin Architecture**, and programmatic **Seaborn Heatmaps**.

---

## 🏛 Context & Evolution

- **Version 1 (Google Sheets):** Maintained 340+ days of continuous tracking across 16,320 30-minute time blocks. As the formula matrix grew, cloud recalculation times degraded and broke conditional formatting.
- **Version 2 (Local Engine):** Consolidated into a local web application running locally on your workstation, accessible seamlessly over local Wi-Fi or Tailscale on mobile devices (Android / iOS PWA). Replaces tedious cell-by-cell typing with rapid click-and-drag batch logging, instant `onblur` auto-saving, universal viewport-aware autocomplete, interactive hover inspection, and automated remote Git versioning.

---

## ⚡ Core Architecture

> 📖 **Comprehensive Architectural Map:** For an in-depth codebase map, line navigation index, and contributor playbook, see [ARCHITECTURE.md](ARCHITECTURE.md).

```
Browser UI (Desktop / Mobile PWA)
       │
       ▼  (Async JSON POST on blur / batch apply)
FastAPI Local Backend (localhost:8050)
       ├──► Atomic Upsert ──► data/time_logs.csv (QUOTE_MINIMAL)
       │                              │
       │                              ▼ (Optional Background Thread)
       │                      Subprocess Git Auto-Push (Private Repo)
       │
       ├──► Seaborn Engine ──► 2s Debounced Heatmap PNG (48×N Matrix, 7 Palettes)
       │                              │
       │                              ▼
       └──► Instant UI Reload ◄───────┘
```

- **Frontend:** Vanilla ES6+, Semantic HTML5, and CSS3 following a **Tokyo Night Dark** aesthetic (`#1a1b26`) styled with the **JetBrains Mono** font and macOS glassmorphism.
- **Backend:** FastAPI, Uvicorn, and Python standard threading/asyncio.
- **Storage Layer:** Human-readable flat CSV (`data/time_logs.csv`), ensuring full local privacy (gitignored) paired with a rich cold-start template suite (`defaults/`) that automatically initializes on first boot.
- **Visualization:** Python Seaborn & Matplotlib generating a continuous longitudinal heatmap (Dates on Y-axis $\times$ 48 blocks on X-axis) with 7 distinct theme palettes.
- **Auto-Sync Worker:** Background thread worker for optional private Git backup or instant manual CSV exports.

---

## ⏱ The 48-Block Day & Tagging System

A day is partitioned into exactly **48 blocks** of 30 minutes, spanning `0000 - 0030` (index `0`) to `2330 - 0000` (index `47`).

### Natural Language & Metadata Extraction
Entries are written naturally (e.g. `Working on compiler #csd1001 #projects` or `Lunch with family #lunch #social`). 
- **Regex Tag Parser:** Uses `r'#([a-zA-Z0-9_&]+)'` (case-insensitive, requiring `#` to avoid false positives).
- **Primary Category:** The *first* extracted tag dictates the `primary_category_code` used for heatmap rendering.
- **Tag Preservation:** All tags are extracted and stored in `all_tags_array` (semicolon-delimited, e.g. `csd1001;projects`) for queries and analytics.
- **Default / Unmatched:** Missing or unknown tags default to code `-1` (*Unmatched*).

### Canonical Category Palette

| Code | Category | Hex Color | Color Swatch | Representative Tags |
|:---:|:---|:---:|:---:|:---|
| `-2` | **Unfilled** | `Canvas Bg` | ⬜ Transparent | Blank / unlogged blocks (no red clutter) |
| `-1` | **Unmatched** | `#565f89` | 🪨 Neutral Slate | Untagged text or unrecognized hashtags |
| `0` | **Sleep** | `#1a237e` | 🟦 Deep Blue | `#sleep`, `#asleep`, `#nap` |
| `1` | **Study** | `#e65100` | 🟧 Dark Orange | `#math`, `#phy`, `#cs`, `#study`, `#chem`, `#eng`, `#notes`, academic courses |
| `2` | **School** | `#fbc02d` | 🟨 Yellow | `#college`, `#exams`, `#snu`, `#uni`, `#practicals`, `#pace`, university courses |
| `3` | **Projects** | `#4a148c` | 🟪 Deep Purple | `#coding`, `#mnemosyne`, `#write`, `#ai`, `#portfolio` |
| `4` | **Exercise** | `#1b5e20` | 🟩 Dark Green | `#gym`, `#run`, `#cardio`, `#walk`, `#swim`, `#cycle` |
| `5` | **Social** | `#e91e63` | 🟪 Pink | `#friends`, `#family`, `#party`, `#social`, `#call`, `#club` |
| `6` | **Rest & Recuperation** | `#03a9f4` | 🟦 Light Blue | `#yt`, `#movie`, `#r&r`, `#games`, `#tv`, `#insta`, `#odyssey` |
| `7` | **Chores** | `#795548` | 🟫 Brown | `#cleaning`, `#admin`, `#shower`, `#packing`, `#morning`, `#setup` |
| `8` | **Travel** | `#009688` | 🟩 Teal | `#metro`, `#train`, `#flight`, `#travel`, `#auto`, `#audi`, `#uber` |
| `9` | **Miscellaneous** | `#9e9e9e` | ⬜ Grey | `#meal`, `#lunch`, `#dinner`, `#brekkie`, `#waiting`, `#misc` |

### Custom Tags & University Course Taxonomies
- **Custom Tag Persistence:** Custom user tags are persisted in [`tags_custom.json`](file:///C:/MyData/MyFiles/Programming/Projects/Mnemosyne/tags_custom.json) and dynamically loaded alongside built-in categories.
- **Batch Tag Registration:** Register multiple semester courses (e.g., `#csd1001, #sns1001, #ece1001, #phy1011, #soe4801, #mat1003`) into target categories simultaneously via the Tag Directory modal or `POST /api/tags/batch`.
- **Visual Markers:** Custom tags are marked with a distinct badge in the Tag Directory and participate in universal autocomplete suggestions.

---

## 🖥️ Workspace Panes & Features

### 1. 📊 The 4-Pane Workspace
- **Pane 1: Weekly Spreadsheet Matrix:** Spreadsheet grid with 4 flexible horizon views:
  - **Dynamic Rolling Week (`Today - Today+6`):** Forward-looking 7-day rolling window starting from the current day of the week (e.g. `Wed–Tue`, `Tue–Mon`) providing an actionable outlook.
  - **Mon–Sun:** Standard academic/calendar week (Monday → Sunday).
  - **Sun–Sat:** Traditional calendar week starting on Sunday.
  - **3 Days:** Focused triad (Yesterday, Today, Tomorrow) for rapid short-term logging.
  Includes in-cell editing with instant focus autocomplete, category color indicators, and zero red clutter for unfilled blocks.
- **Pane 2: Scoped Longitudinal Heatmap:** Timeframe scopes (`7d`, `14d`, `30d`, `90d`, `All Time`) and Category Isolation focus mode (click any category in the legend to dim non-selected blocks). Unfilled blocks render completely blank on the theme's canvas.
- **Pane 3: Last Week Inspector:** Side-by-side comparison between today and 7 days ago, with single-block duplicate button and full-day auto-fill.
- **Pane 4: Time Breakdown & Stats:** Category allocation progress bars, daily/weekly coverage percentage, and top activity tags.

---

### 2. 🎨 Themes & Heatmap Palette Engine

#### Global UI Themes (6 VS Code Themes + Wallpaper Glass)
Switch dynamically from the header dropdown; preference is persisted in browser storage:
1. **Tokyo Night Dark** (Default)
2. **Ayu Dark (Lighter)**
3. **Abyss**
4. **Black Ocean (OLED Pitch Black)**
5. **GitHub Dark Default**
6. **Catppuccin Mocha**

#### Dedicated Heatmap Theme Engine (7 Curated Palettes)
When viewing the Heatmap pane, an additional **Heatmap Palette Picker** appears in the subbar:
1. **Tokyo Night:** Classic balanced contrast tuned to the default app theme.
2. **Monochromatic Emerald:** GitHub contribution graph aesthetic using shades of emerald and forest green.
3. **Cyberpunk Neon:** High-saturation, high-energy neon spectrum (cyan, magenta, electric yellow).
4. **Sunset Horizon:** Warm twilight gradient spanning deep violet, magenta, and amber.
5. **High Contrast Colorblind-Safe:** Accessible, distinct multi-hue palette designed for maximum visual clarity.
6. **Deep Ocean Blues:** Cool marine spectrum transition from pale aqua to abyssal blue.
7. **Autumn Twilight:** Earthy organic tones of ochre, russet, and moss green.

---

### 3. ⚡ Speed & Flow Tools

- **✨ Universal Viewport-Aware Autocomplete:**
  - **Fixed Viewport Positioning:** Uses `position: fixed` with dynamic bounding-rect collision detection, preventing suggestions from being clipped by scrollable containers or modals.
  - **Automatic Upward Flip:** Flips upwards automatically when an input is close to the bottom viewport edge.
  - **Click-to-Suggest:** Focusing or clicking on any block input immediately brings up contextual suggestions without requiring you to type first.
  - **Recent 30-Day Tag Prioritization (`Today - 30d`):** Recommends tags used within the last 30 days so seasonal tags (e.g. past semester courses or holiday tags) do not clutter active workflows.
  - **Omnipresent Coverage:** Active across cell inputs, floating batch selection bar, search filters, and Find & Replace fields.
- **🖱️ Desktop Drag-to-Select & Floating Batch Bar:** Click and drag vertically across multiple blocks to select consecutive hours. A floating action bar lets you enter the activity once with full autocomplete and apply it with `Enter`.
- **📱 Mobile "Select Mode" (Titan):** Dedicated header toggle allowing touch selection of blocks without conflicting with native browser scrolling.
- **⏱️ Live "Now" Indicator:** Glowing border and "NOW" badge on today's active 30-minute block, with a `[⏱️ Now]` jump button that smoothly centers your timeline.
- **⚡ Quick-Tap Tags Bar:** One-tap pill strip right above the timeline showing your top frequent tags for rapid logging without typing.
- **🔍 Longitudinal Query Engine & Find & Replace:**
  - Press `/` to open the search modal.
  - **Query & Analytics Tab:** Search by tag, category, keyword, or date range. Computes total hours, matching block counts, and chronological date occurrences.
  - **Find & Replace Tab:** Batch find and replace text across your historical logs with safe preview counts and impact analysis before atomic committing.
- **🏷️ Interactive Glassmorphism Tooltips:** Custom frosted-glass `#app-tooltip` displays category names, color swatches, and extracted tags when hovering over timeline blocks or heatmap cells without intrusive native browser tooltips.
- **🖼️ Custom Wallpaper & macOS Frosted Glass:** Upload any background image (saved securely in browser storage). Features adjustable sliders for Frosted Glass Blur (0–40px) and Glass Panel Tint (0–95%) with authentic macOS glassmorphism across all tiles and headers.
- **🧭 Guided Tutorial:** On-demand interactive onboarding tour launched directly from the Keyboard Shortcuts modal (`?`).
- **📋 Markdown Recap Exporter:** In Pane 4, copy or download a clean Markdown summary of your day, week, or month ready for Obsidian or Notion.
- **🔮 University Timetable & Quick Course Builder:** Weekly recurring class schedule (`timetable_template.json`) shows faint ghost infill on unfilled blocks with a `👻 GHOST` tag. Commit with one click or <kbd>Enter</kbd>. Custom modal editor includes one-click buttons for SNU courses (`+ CSD1001`, `+ MAT1003`, etc.) accessible from the header, weekly grid, and daily timeline.
- **🎯 Coursework Pacing & Target Allocator:** Real-time weekly progress tracker for academic courses (`#csd1001`, `#mat1003`, etc.) showing progress bars and status indicators (`Lagging`, `On Track`, `Target Met`) against targets in `course_targets.json`.
- **🌙 Chronobiology & Circadian Rhythm Analytics:** 30-day circadian analysis calculating average sleep duration, weekday vs. weekend sleep midpoint using circular statistics, Social Jetlag (in minutes), chronotype classification (Lark to Night Owl), and a 48-block diurnal focus distribution graph.
- **📊 Extended Focus Analytics (Deep Work & SRI):**
  - **Deep Work Ratio & Focus Density:** High-cognition hours (Study + School + Projects) vs leisure/recharge hours, and % of waking time spent in focus.
  - **Sleep Regularity Index (SRI):** 0–100% circadian stability metric tracking state consistency across 24-hour intervals.
  - **Day-of-Week Focus Rhythm:** Identifies your peak **Power Day** (Thursday at 4.1h) vs **Recharge Day** (Saturday at 2.3h).
  - **Diurnal Quadrants:** Visual breakdown across Late Night (00–06), Morning (06–12), Afternoon (12–18), and Evening (18–24).
  - **Focus Bout Endurance:** Longest uninterrupted focus stretch today and 30-day average unbroken study bout.
- **ℹ️ Interactive Scientific Hover Tooltips:** Every analytics card, chronobiology metric, and diurnal bar features glassmorphic hover tooltips explaining the scientific context and calculation logic.
- **🏛️ The Muses & Constellations Release Architecture:** Elegant mythological release system named after the Nine Muses and celestial stars (`/api/system/releases`), complete with an in-app "About & Release Lore" modal (`v2.4 Calliope / Vega`).
- **⚙️ Settings & Decoupled Architecture:** In-app configuration modal allowing users to customize their Obsidian vault directory with live path verification, toggle daily notes integration, view data storage stats, and export full CSV backups on demand.
- **📝 Daily Headline / Micro-Log:** High-level narrative banner per day in the timeline header and weekly matrix column headers (`headlines.json`).
- **💎 Obsidian Vault Direct Sync:** One-click / automated export directly into your Obsidian daily journal (`07_Journals/YYYY.MM.DD, Ddd, Mmmmm D[st|nd|rd|th].md`). Appends/updates the `### ⏳ Mnemosyne Log` callout and checks off `- [x] [[Project Mnemosyne|Mnemosyne]]` under `### 📅 Dailies`.
- **⌨️ Vim Modal Navigation (`Alt+V`):** Power-user modal keyboard flow with `NORMAL`, `INSERT`, and `VISUAL` modes, supporting `j`/`k`, `h`/`l`, `V`, `yy` (yank), `p` (paste), `x`/`dd` (delete), and `:w` (git sync).
- **🔄 Decoupled Git Auto-Push with Deadlock Protection:** Background worker targets your private `data/` repository independently from the application code. Features non-blocking 5s debounce, automatic terminal prompt suppression (`GIT_TERMINAL_PROMPT=0`), a strict 30s timeout guard to prevent background push deadlocks, and graceful push skipping if no remote `origin` is configured.
- **🖥️ Compact Hover-Expanding Header & Layout Stability:** Header control buttons collapse into sleek glassmorphic icons that expand smoothly on desktop hover to maximize screen real estate, paired with strict 7-column headline grid alignment in the Weekly Matrix.
- **🚀 Advanced CLI Controls & Global Symlink Support:** First-class launcher commands with `./run.sh desktop`, `./run.sh status`, `./run.sh stop`, automatic browser tab launch (`-o` / `--open`), smart venv detection (`venv` / `.venv`), and full symlink awareness (`readlink -f`).

### 3. Modular Workspace, Split-Dock, Command Palette & 7-Plugin System
- **🧭 3-Zone Split-Dock (`static/dock.js`):** Collapsible left/right sidebars and drag-and-drop pane tabs (Weekly Matrix, Heatmap, Last Week, Breakdown, Month, YAAG, Sleep Lab, Timetable) with persistent layout state.
- **⌘ Command Palette (`Ctrl+K` / `static/palette.js`):** Instant fuzzy-search palette for jumping to dates (`Today`, `Now`), switching panes, changing themes, opening Tag Directory/Settings, and triggering plugin actions.
- **🎨 Custom & Editable Categories (`data/categories.json`):** Add, rename, recolor, and assign emojis to custom categories (`code >= 10`) in **Tag Directory → Manage Categories**; `HeatmapGenerator` dynamically renders custom category colors.
- **🧹 Clean Slate Sample Data Reset:** First-run launches seed 30 days of sample student data (`is_sample_data: true`) with a dismissible top banner. Click **Clear Sample Data & Start Fresh** (or use **Settings → Data Management**) to archive a backup to `data/backups/` and start fresh while keeping starter tags.
- **🧩 7-Plugin Modular Architecture (`plugins/`):**
  1. `academic_hub` — Coursework pacing targets and university course tracking.
  2. `timetable_sync` — Recurring class schedule templates, `.ics` calendar import, and ghost infill.
  3. `calendar_horizons` — Month and Year-at-a-Glance (YAAG) calendar views.
  4. `circadian_sleep` — Sleep Regularity Index (SRI), circular sleep midpoint, and chronotype lab.
  5. `tag_macros` — Shorthand text expansion and deterministic auto-tagging rules.
  6. `obsidian_sync` — Direct daily journal export (`07_Journals/*.md`) and habit checkoff.
  7. `gdrive_backup` — Timestamped zip snapshots to local mirror folders or Google Drive.

### 4. 1-Page Visual Quickstart
1. **Launch & Explore:** Open Nemo (desktop app or `http://localhost:8050`). Browse the pre-seeded 30-day sample schedule, heatmap, and analytics tabs.
2. **Log Time in 30-Min Blocks:** Click or drag across blocks in the **Daily Timeline** or **Weekly Matrix** and type naturally with `#tags` (e.g., `Compiler lab #csd1001 #study`). Press `Ctrl+K` anytime for quick navigation.
3. **Customize Categories & Plugins:** Open **Tag Directory → Manage Categories** to create custom categories, and open **Settings (⚙️)** to enable/configure any of the 7 plugins or import/export CSV backups.
4. **Start Fresh:** When ready to track your own life, click **Clear Sample Data & Start Fresh** in the top banner (a pre-reset backup is saved automatically).
5. **Generate Screenshots (Optional):** Run `python scripts/capture_screenshots.py` while the server is running to capture clean UI screenshots into `docs/screenshots/`.

---

## ⌨️ Keyboard Shortcuts

Press `?` anywhere in the app to view the interactive shortcuts cheat-sheet and tutorial:

| Key | Action |
|:---:|:---|
| <kbd>t</kbd> | Jump to Today |
| <kbd>n</kbd> | Jump to Current 30-min block (Now) |
| <kbd>1</kbd> – <kbd>4</kbd> | Switch Workspace Panes (Weekly, Heatmap, Last Week, Stats) |
| <kbd>j</kbd> / <kbd>k</kbd> | Move down / up time blocks |
| <kbd>h</kbd> / <kbd>l</kbd> | Move previous / next day |
| <kbd>Alt</kbd> + <kbd>v</kbd> | Toggle Vim Modal Navigation (`NORMAL` / `INSERT` / `VISUAL`) |
| <kbd>i</kbd> / <kbd>Enter</kbd> | Edit focused block |
| <kbd>V</kbd> | Visual block range selection (in Vim mode) |
| <kbd>y</kbd><kbd>y</kbd> | Yank (copy) focused / selected block text |
| <kbd>p</kbd> | Paste yanked text into focused block |
| <kbd>x</kbd> / <kbd>d</kbd><kbd>d</kbd> | Delete / clear focused block |
| <kbd>:</kbd><kbd>w</kbd> | Write / trigger immediate Git push |
| <kbd>/</kbd> | Open Search & Find & Replace Drawer |
| <kbd>?</kbd> | Toggle Keyboard Shortcuts & Guided Tutorial |
| <kbd>Esc</kbd> | Dismiss modals, autocomplete dropdowns, or exit to NORMAL mode |

---

## 📂 Project Structure

```
Mnemosyne/
├── app.py                      # FastAPI core, DataEngine, atomic upsert, analytics, categories & diagnostics API
├── desktop.py                  # Zero-terminal native desktop window wrapper (pywebview + in-process Uvicorn)
├── mnemosyne.spec              # PyInstaller --onedir build spec (Windows, macOS, Linux)
├── setup.py                    # Interactive setup & plugin manager (python setup.py / ./run.sh setup)
├── run.py                      # Multi-platform launcher (--desktop, -o/--open, port/host bindings, --reload)
├── run.bat                     # Windows Explorer one-click launcher
├── run_silent.vbs              # Windows zero-terminal silent launcher (pythonw.exe run.py --desktop)
├── run.sh                      # Linux / macOS launcher (desktop, status, stop, setup subcommands)
├── requirements.txt            # Core server Python dependencies
├── requirements-desktop.txt    # Desktop & packaging dependencies (pywebview, pyinstaller)
├── test_app.py                 # Automated unit test suite (36 tests covering API, plugins & Phase 4/5)
├── scripts/
│   └── capture_screenshots.py  # Automated Playwright screenshot generator for docs/screenshots/
├── .github/workflows/
│   ├── test.yml                # Multi-OS matrix CI tests (Ubuntu, Windows, macOS)
│   └── release.yml             # Automated PyInstaller desktop release builds on v* tags
│
├── plugins/                    # 7-Plugin modular architecture
│   ├── base.py                 # BasePlugin abstract class & lifecycle interface
│   ├── manager.py              # PluginManager discovery, registration, toggle & settings engine
│   ├── academic_hub/           # Coursework pacing & target allocations
│   ├── calendar_horizons/      # Month & Year-at-a-Glance (YAAG) calendar views
│   ├── circadian_sleep/        # Sleep Regularity Index & chronobiology lab
│   ├── gdrive_backup/          # Zip snapshots & local/Google Drive backup
│   ├── obsidian_sync/          # Obsidian daily note & checklist sync
│   ├── tag_macros/             # Shorthand expansion & auto-tagging rules
│   └── timetable_sync/         # Recurring timetable, .ics import & ghost infill
│
├── defaults/                   # [COMMITTED] Seed templates & 30-day realistic sample data
│   ├── categories.sample.json  # Default category metadata (-2..9)
│   ├── time_logs.sample.csv    # 30-day student sample schedule
│   ├── headlines.sample.json   # Narrative sample micro-logs
│   ├── tags_default.json       # Starter tag mappings
│   ├── timetable_template.sample.json
│   ├── course_targets.sample.json
│   └── config.sample.json      # Default settings template
│
├── data/                       # [GITIGNORED / AppData in frozen builds] Private user database
│   ├── time_logs.csv           # Active user 48-block longitudinal time logs
│   ├── categories.json         # Active user canonical & custom categories
│   ├── headlines.json          # Active user daily headlines
│   ├── tags_custom.json        # Active user custom tag mappings
│   ├── timetable_template.json # Active user class schedule
│   ├── course_targets.json     # Active user semester targets
│   ├── config.json             # Active user settings & plugin toggles
│   ├── heatmap.png             # Generated longitudinal Seaborn heatmap cache
│   └── backups/                # Automatic pre-reset and pre-import CSV backups
│
└── static/                     # Frontend web application assets (PWA enabled)
    ├── index.html              # Responsive interface, 3-zone dock & modals
    ├── style.css               # Styling, 6 themes, glassmorphic tokens
    ├── script.js               # Core frontend controller, drag selection, autocomplete, Vim, settings
    ├── dock.js                 # 3-Zone Split-Dock & collapsible sidebar manager
    ├── palette.js              # Command Palette (Ctrl+K) engine
    ├── timetable.js            # Timetable builder & .ics import UI
    ├── sw.js                   # Service Worker providing PWA offline asset caching
    └── manifest.json           # Web App Manifest for mobile installation
```

---

## 🚀 Getting Started

### Option A (Recommended): Zero-Terminal Desktop App (Windows, macOS, Linux)

No Python, terminal, or `git clone` required:

1. Download the latest archive for your OS from **GitHub Releases**:
   - **Windows:** `Mnemosyne-Windows-x64.zip` — extract and double-click `Mnemosyne.exe`
   - **macOS:** `Mnemosyne-macOS.zip` — extract and open `Mnemosyne.app`
   - **Linux:** `Mnemosyne-Linux-x64.tar.gz` — extract and run `./Mnemosyne/Mnemosyne`
2. Your personal logs, categories, and settings are stored safely in your OS user data directory (`%LOCALAPPDATA%\Mnemosyne\data`, `~/Library/Application Support/Mnemosyne/data`, or `~/.local/share/mnemosyne/data`), so upgrading the app never overwrites your data.

### Option B: Developer Setup (`git clone`)

#### 1. Requirements & Setup

Ensure Python 3.10+ and Git are installed on your system.

```bash
# Clone the repository
git clone https://github.com/utkarsh01138/Mnemosyne.git
cd Mnemosyne

# Create virtual environment
python -m venv .venv

# On Windows:
.\.venv\Scripts\pip install -r requirements.txt
# Optional native desktop window support:
.\.venv\Scripts\pip install -r requirements-desktop.txt

# On Linux / macOS:
source .venv/bin/activate
pip install -r requirements.txt
# Optional native desktop window support:
pip install -r requirements-desktop.txt
```

#### 2. Running the App
- **Windows (Silent / No Terminal):** Double-click `run_silent.vbs` (launches native desktop window if `pywebview` is installed, else opens browser) or `run.bat`.
- **Linux / macOS:**
  ```bash
  # Launch native desktop window (falls back to browser if pywebview is not installed)
  ./run.sh desktop

  # Start web server
  ./run.sh

  # Check status / stop / interactive setup
  ./run.sh status
  ./run.sh stop
  ./run.sh setup
  ```

> 💡 **Global CLI Shortcut:** `run.sh` is symlink-aware (`readlink -f`). You can symlink it to your user path for instant access from any directory:
> ```bash
> ln -s "$(pwd)/run.sh" ~/.local/bin/mnemosyne
> mnemosyne status
> mnemosyne
> ```

#### Option B: Terminal (CLI Flags & Options)
```bash
# Windows
.\.venv\Scripts\python.exe run.py -o

# Linux / macOS
python3 run.py -o
```

**Supported Flags:**
- `-o`, `--open`: Automatically opens your default web browser tab to `http://localhost:8050` upon startup.
- `--reload`: Enables hot-reloading on Python file edits (development mode).
- `--host <IP>`: Binds to a specific host interface (defaults to `0.0.0.0` for LAN/Tailscale access).
- `--port <PORT>`: Binds to a custom port (e.g. `python run.py --port 8080` or `python run.py 8080`).

> 💡 **Cold Start:** On the very first launch, Mnemosyne automatically seeds a complete 30-day realistic sample student log from `defaults/` into `data/`, so all analytics, chronobiology curves, and timetable overlays render immediately! Configure your Obsidian vault path or export full backups anytime via **Settings (⚙️)** in the top bar.

### 3. Accessing the Web App

- **Desktop / Laptop:** [http://localhost:8050](http://localhost:8050)
- **Mobile Devices (LAN / Tailscale):** `http://<YOUR-IP>:8050` (Add to Home Screen for a standalone fullscreen PWA experience)

---

## 🔒 Local-First & Privacy Philosophy

- **Zero Cloud Tracking:** Mnemosyne contains zero third-party analytics, tracking pixels, or remote telemetry.
- **Strict Data Isolation:** All your behavioral data, personal notes, timetables, and custom tags live exclusively in the `.gitignore`d `data/` directory.
- **Public Repo Safety:** Pushing commits to GitHub will never broadcast your private tracking data. You can export complete CSV backups with one click in Settings (⚙️).
- **Optional Obsidian Integration:** Syncing daily logs to Obsidian is entirely optional and configurable in Settings.

---

## 🧪 Testing & Verification

Run the comprehensive automated test suite (31 unit tests across all routes and engines):

```powershell
# Windows
.\.venv\Scripts\python.exe -u -m unittest -v test_app.py

# Linux / macOS
python3 -u -m unittest -v test_app.py
```

The automated test suite verifies 31 integration assertions:
- Regular expression hashtag parsing and semicolon array normalization
- Canonical and custom tag category classification
- Atomic single-block and multi-block upserts in `data/time_logs.csv`
- Dynamic rolling horizon calculations (`Today - Today+6`)
- Viewport-aware suggestion retrieval and 30-day recency filtering
- Custom tag additions and batch registration endpoints (`/api/tags/batch`)
- Find & Replace query preview and atomic bulk application
- Scoped Seaborn heatmap rendering with custom palette configurations
- Daily headline CRUD endpoints (`/api/headline`)
- University timetable template and ghost infill generation (`/api/timetable/*`)
- Coursework pacing calculations and targets management (`/api/course-pacing`, `/api/course-targets`)
- Chronobiology and circadian metrics calculation (`/api/chronobiology`)
- Obsidian daily journal direct synchronization (`/api/export/obsidian`)
- System settings and cold-start state management (`/api/settings`)
- Data backup export streaming (`/api/export/backup`)
- Extended analytics calculation: Deep work ratio, SRI, Day-of-week rhythm (`/api/stats/extended`)
- Release metadata and lore endpoint (`/api/system/releases`)

---

## 📜 CSV Schema Specification

[`data/time_logs.csv`](file:///C:/MyData/MyFiles/Programming/Projects/Mnemosyne/data/time_logs.csv) uses a strict flat 6-column schema with `QUOTE_MINIMAL`:

| Column | Type | Description | Example |
|:---|:---:|:---|:---|
| `date` | `string` | ISO 8601 date (`YYYY-MM-DD`) | `2026-01-25` |
| `block_index` | `int` | Integer index between `0` and `47` | `26` |
| `time_label` | `string` | Time interval label | `1300 - 1330` |
| `entry` | `string` | Raw natural language description with hashtags | `Making compiler notes #csd1001 #study` |
| `primary_category_code` | `int` | First resolved category code (`-1` to `9`) | `1` |
| `all_tags_array` | `string` | Semicolon-delimited list of all extracted tags | `csd1001;study` |

---

## 📄 License

This project is licensed under the [MIT License](LICENSE) — feel free to use, modify, and distribute it for personal or academic workflows.
