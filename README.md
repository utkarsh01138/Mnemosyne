# Project Mnemosyne v2

> *“Mnemosyne — The Greek goddess of memory, fitting for a system designed to maintain longitudinal memory of personal behavior over time.”*

**Project Mnemosyne v2** is a unified, high-speed, local personal time-tracking web application designed to sustainably track 100% of daily time. It eliminates the computational latency of cloud spreadsheets through local storage, atomic CSV upserts, an automated background Git synchronization engine, and programmatic Seaborn heatmaps.

---

## 🏛 Context & Evolution

- **Version 1 (Google Sheets):** Maintained 340+ days of continuous tracking across 16,320 30-minute time blocks. As the formula matrix grew, cloud recalculation times degraded and broke conditional formatting.
- **Version 2 (Local Engine):** Consolidated into a local web application running on the primary workstation (**HAL**), accessible over LAN and Tailscale on mobile (**Titan**). Replaces tedious cell-by-cell typing with rapid click-and-drag batch logging, instant `onblur` auto-saving, and automated remote Git versioning.

---

## ⚡ Core Architecture

```
Browser UI (Desktop / Mobile)
       │
       ▼  (Async JSON POST on blur / batch apply)
FastAPI Local Backend (HAL :8050)
       ├──► Atomic Upsert ──► Local time_logs.csv (QUOTE_MINIMAL)
       │                              │
       │                              ▼ (5s Debounced Thread Worker)
       │                      Subprocess Git Auto-Push (origin/main)
       │
       ├──► Seaborn Engine ──► 2s Debounced Heatmap PNG (48×N Matrix)
       │                              │
       │                              ▼
       └──► Instant UI Reload ◄───────┘
```

- **Frontend:** Vanilla ES6+, Semantic HTML5, and CSS3 following a **Tokyo Night Dark** aesthetic (`#1a1b26`) styled with the **JetBrains Mono** font.
- **Backend:** FastAPI, Uvicorn, and Python standard threading/asyncio.
- **Storage Layer:** Human-readable flat CSV (`time_logs.csv`), ensuring full Git history auditability without opaque database binaries.
- **Visualization:** Python Seaborn & Matplotlib generating a continuous longitudinal heatmap (Dates on Y-axis $\times$ 48 blocks on X-axis).
- **Auto-Sync Worker:** 5-second debounced thread worker executing `git add`, `git commit`, and `git push` after typing idle time.

---

## ⏱ The 48-Block Day & Tagging System

A day is partitioned into exactly **48 blocks** of 30 minutes, spanning `0000 - 0030` (index `0`) to `2330 - 0000` (index `47`).

### Natural Language & Metadata Extraction
Entries are written naturally (e.g. `Working on compiler #cs #projects` or `Lunch with family #lunch #social`). 
- **Regex Tag Parser:** Uses `r'#([a-zA-Z0-9_&]+)'` (case-insensitive, requiring `#` to avoid false positives).
- **Primary Category:** The *first* extracted tag dictates the `primary_category_code` used for heatmap rendering.
- **Tag Preservation:** All tags are extracted and stored in `all_tags_array` (semicolon-delimited, e.g. `cs;projects`) for future queries.
- **Default / Unmatched:** Missing or unknown tags default to code `-1` (*Unmatched*).

### Canonical Category Palette

| Code | Category | Hex Color | Color Swatch | Representative Tags |
|:---:|:---|:---:|:---:|:---|
| `-2` | **Unfilled** | `Canvas Bg` | ⬜ Transparent | Blank / unlogged blocks (no red clutter) |
| `-1` | **Unmatched** | `#565f89` | 🪨 Neutral Slate | Untagged text or unrecognized hashtags |
| `0` | **Sleep** | `#1a237e` | 🟦 Deep Blue | `#sleep`, `#asleep`, `#nap` |
| `1` | **Study** | `#e65100` | 🟧 Dark Orange | `#math`, `#phy`, `#cs`, `#study`, `#chem`, `#eng`, `#notes` |
| `2` | **School** | `#fbc02d` | 🟨 Yellow | `#college`, `#exams`, `#snu`, `#uni`, `#practicals`, `#pace` |
| `3` | **Projects** | `#4a148c` | 🟪 Deep Purple | `#coding`, `#mnemosyne`, `#write`, `#ai`, `#portfolio` |
| `4` | **Exercise** | `#1b5e20` | 🟩 Dark Green | `#gym`, `#run`, `#cardio`, `#walk`, `#swim`, `#cycle` |
| `5` | **Social** | `#e91e63` | 🟪 Pink | `#friends`, `#family`, `#party`, `#social`, `#call`, `#club` |
| `6` | **Rest & Recuperation** | `#03a9f4` | 🟦 Light Blue | `#yt`, `#movie`, `#r&r`, `#games`, `#tv`, `#insta`, `#odyssey` |
| `7` | **Chores** | `#795548` | 🟫 Brown | `#cleaning`, `#admin`, `#shower`, `#packing`, `#morning`, `#setup` |
| `8` | **Travel** | `#009688` | 🟩 Teal | `#metro`, `#train`, `#flight`, `#travel`, `#auto`, `#audi`, `#uber` |
| `9` | **Miscellaneous** | `#9e9e9e` | ⬜ Grey | `#meal`, `#lunch`, `#dinner`, `#brekkie`, `#waiting`, `#misc` |

---

## ✨ Features

- **Desktop Drag-to-Select:** Click and drag vertically across multiple blocks to select consecutive hours. A floating action bar lets you enter the activity once and apply it to the entire span with `Enter`.
- **Mobile "Select Mode" (Titan):** Dedicated header toggle allowing mobile touch selection of blocks without conflicting with native browser scrolling.
- **Instant `onblur` Auto-Save:** No manual save button. Editing any block saves to disk immediately upon clicking away.
- **Live Git Auto-Push Pill:** Shows real-time sync state (`Git Pending (5s)` $\to$ `Git Syncing...` $\to$ `Git Synced`). Click the pill at any time to inspect status or retry a push.
- **Live Heatmap Viewer:** Auto-refreshes 2 seconds after edits. Includes a legend and jump-to-latest control.
- **Longitudinal Query Engine (`/analytics/search`):** Search by `#tag`, category, date range, or text keyword. Calculates total hours logged, matching block count, and lists matching dates.
- **Configurable Ports & Conflict Detection:** Defaults to port `8050`, customizable via CLI (`run.py 8080`) or environment variable (`$env:PORT`), with auto-detection of occupied ports.

---

## 🖥️ Workspace Panes & Features

### 1. 📊 The 4-Pane Workspace
- **Pane 1: Weekly Spreadsheet Matrix:** Spreadsheet grid with 4 flexible horizon views:
  - **Mon–Sun:** Standard academic/calendar week (Monday → Sunday).
  - **Sun–Sat:** Traditional week starting on Sunday.
  - **7 Days:** Rolling 7 continuous days from selected date or today.
  - **3 Days:** Focused triad (Yesterday, Today, Tomorrow) for rapid short-term logging.
  Includes in-cell editing with instant auto-save and zero red clutter for unfilled blocks.
- **Pane 2: Scoped Longitudinal Heatmap:** Timeframe scopes (`7d`, `14d`, `30d`, `90d`, `All Time`) and Category Isolation focus mode (click any category in legend to dim non-selected blocks). Unfilled blocks render completely blank on the theme's canvas.
- **Pane 3: Last Week Inspector:** Side-by-side comparison between today and 7 days ago, with single-block duplicate button and full-day auto-fill.
- **Pane 4: Time Breakdown & Stats:** Category allocation progress bars, coverage percentage, and top activity tags.

### 2. ⚡ Speed & Flow Tools
- **⏱️ Live "Now" Indicator:** Glowing border and "NOW" badge on today's active 30-minute block, with a `[⏱️ Now]` jump button that smoothly centers your timeline.
- **⚡ Quick-Tap Tags Bar:** One-tap pill strip right above the timeline showing your top frequent tags for rapid logging without typing.
- **✨ Smart Autocomplete & Hashtag Detection:** 
  - Typing `#` explicitly activates tag suggestions with letter-by-letter prefix matching (e.g. `#w` suggests `#walk`, `#writing`, etc.).
  - Contextual "Same time last week" suggestions are displayed only when relevant; if you type text that doesn't match last week, suggestions stop automatically.
  - Pressing `Enter` commits your typed entry directly without accidental suggestion overwriting (use arrow keys or `Tab` to deliberately pick a suggestion).
- **🖼️ Custom Wallpaper & macOS Frosted Glass:** Upload any background image (saved securely in browser storage). Features adjustable sliders for Frosted Glass Blur (0–40px) and Glass Panel Tint (20–95%) with authentic macOS glassmorphism across all tiles and headers.
- **📋 Markdown Recap Exporter:** In Pane 4, copy or download a clean Markdown summary of your day, week, or month ready for Obsidian or Notion.

### 3. 🎨 6 VS Code Color Themes + Wallpaper Glass
Switch dynamically from the header dropdown; preference is persisted in browser storage and coordinates Seaborn heatmap re-rendering:
1. **Tokyo Night Dark** (Default)
2. **Ayu Dark (Lighter)**
3. **Abyss**
4. **Black Ocean (OLED Pitch Black)**
5. **GitHub Dark Default**
6. **Catppuccin Mocha**
*(Or pair with your own custom wallpaper for macOS frosted glass).*

### 4. ⌨️ Keyboard Shortcuts
Press `?` anywhere in the app to view the interactive shortcuts cheat-sheet:
| Key | Action |
|:---:|:---|
| <kbd>t</kbd> | Jump to Today |
| <kbd>n</kbd> | Jump to Current 30-min block (Now) |
| <kbd>1</kbd> – <kbd>4</kbd> | Switch Workspace Panes (Weekly, Heatmap, Last Week, Stats) |
| <kbd>j</kbd> / <kbd>k</kbd> | Move down/up time blocks |
| <kbd>h</kbd> / <kbd>l</kbd> | Move previous / next day |
| <kbd>Enter</kbd> | Edit focused block |
| <kbd>/</kbd> | Open Search & Query Engine |
| <kbd>?</kbd> | Toggle Keyboard Shortcuts Guide |
| <kbd>Esc</kbd> | Dismiss modals, autocomplete, or clear selection |

### 5. 📱 Titan Mobile PWA (Add to Home Screen)
Includes `manifest.json`, vector icons, and an offline service worker. When opened on mobile (Titan via LAN or Tailscale), tap **Add to Home Screen** in Chrome/Safari to launch as a full-screen, native-feeling app without browser toolbars.

---

## 📂 Project Structure

```
Mnemosyne/
├── app.py                      # FastAPI core, atomic upsert engine, Git worker & heatmap task
├── migrate.py                  # One-off migration script from legacy wide Sheets CSV
├── run.py                      # Production server launcher with CLI port & host bindings
├── run.bat                     # Windows Explorer one-click launcher
├── requirements.txt            # Python dependencies (FastAPI, Seaborn, Pandas, etc.)
├── test_app.py                 # Automated unit tests for API and data models
├── time_logs.csv               # Seeded & live database (flat 6-column schema)
├── static/
│   ├── index.html              # Tokyo Night Dark responsive interface
│   ├── style.css               # Styling, color tokens, and layout definitions
│   ├── script.js               # Frontend controller, drag selection & debounce timers
│   └── heatmap.png             # Generated Seaborn longitudinal heatmap
└── .venv/                      # Isolated virtual environment
```

---

## 🚀 Getting Started

### 1. Requirements & Setup

Ensure Python 3.10+ and Git are installed:

```powershell
cd C:\MyData\MyFiles\Programming\Projects\Mnemosyne

# Create virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

### 2. Running the Server

#### Option A: One-Click
Double-click `run.bat` in Windows Explorer.

#### Option B: Terminal
```powershell
# Default launch on port 8050
.\.venv\Scripts\python.exe run.py

# Launch on a custom port (e.g. 8080)
.\.venv\Scripts\python.exe run.py 8080
# or
.\.venv\Scripts\python.exe run.py --port 8080
```

### 3. Accessing the Web App

- **Workstation (HAL):** [http://localhost:8050](http://localhost:8050)
- **Mobile (Titan via LAN / Tailscale):** `http://<HAL-IP>:8050`

---

## 🧪 Testing

Run the automated test suite covering tag parsing, category mapping, atomic upserts, heatmap rendering, and search:

```powershell
.\.venv\Scripts\python.exe test_app.py
```

```text
......
----------------------------------------------------------------------
Ran 6 tests in 0.253s

OK
```

---

## 📜 CSV Schema Specification

[`time_logs.csv`](file:///C:/MyData/MyFiles/Programming/Projects/Mnemosyne/time_logs.csv) uses a strict flat 6-column schema with `QUOTE_MINIMAL`:

| Column | Type | Description | Example |
|:---|:---:|:---|:---|
| `date` | `string` | ISO 8601 date (`YYYY-MM-DD`) | `2026-01-25` |
| `block_index` | `int` | Integer index between `0` and `47` | `26` |
| `time_label` | `string` | Time interval label | `1300 - 1330` |
| `entry` | `string` | Raw natural language description with hashtags | `Making this spreadsheet #mnemosyne #projects` |
| `primary_category_code` | `int` | First resolved category code (`-1` to `9`) | `3` |
| `all_tags_array` | `string` | Semicolon-delimited list of all extracted tags | `mnemosyne;projects` |
