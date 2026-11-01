import asyncio
import csv
import datetime
import os
import re
import subprocess
from typing import Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
CSV_PATH = os.path.join(BASE_DIR, "time_logs.csv")
HEATMAP_PATH = os.path.join(STATIC_DIR, "heatmap.png")

# --- Constants & Taxonomy ---
TAG_REGEX = re.compile(r'#([a-zA-Z0-9_&]+)')

CATEGORY_INFO = {
    -1: {"name": "Unmatched", "color": "#ff0000", "description": "Unmatched / Error"},
     0: {"name": "Sleep", "color": "#1a237e", "description": "Sleep, nap, rested"},
     1: {"name": "Study", "color": "#e65100", "description": "Academics, prep, self-study"},
     2: {"name": "School", "color": "#fbc02d", "description": "Classes, exams, college, SNU"},
     3: {"name": "Projects", "color": "#4a148c", "description": "Coding, builds, writing, research"},
     4: {"name": "Exercise", "color": "#1b5e20", "description": "Gym, run, walk, workout"},
     5: {"name": "Social", "color": "#e91e63", "description": "Friends, family, gatherings, calls"},
     6: {"name": "Rest & Recuperation", "color": "#03a9f4", "description": "Media, games, shows, recharge"},
     7: {"name": "Chores", "color": "#795548", "description": "Maintenance, cleaning, personal admin"},
     8: {"name": "Travel", "color": "#009688", "description": "Transit, commute, flights, trips"},
     9: {"name": "Miscellaneous", "color": "#9e9e9e", "description": "Meals, waiting, routine"}
}

TAG_TO_CATEGORY: Dict[str, int] = {
    # 0: Sleep
    'sleep': 0, 'asleep': 0, 'nap': 0,
    # 1: Study
    'math': 1, 'phy': 1, 'physics': 1, 'cs': 1, 'study': 1, 'chem': 1, 'chemistry': 1,
    'eng': 1, 'english': 1, 'notes': 1, 'pyp': 1, 'pyq': 1, 'ece': 1, 'evs': 1,
    'quiz': 1, 'interview': 1, 'duolingo': 1, 'astro': 1,
    # 2: School
    'college': 2, 'exams': 2, 'exam': 2, 'snu': 2, 'uni': 2, 'practicals': 2,
    'pace': 2, 'orientation': 2, 'seminar': 2, 'soe': 2,
    # 3: Projects
    'coding': 3, 'mnemosyne': 3, 'write': 3, 'project': 3, 'projects': 3, 'ai': 3,
    'portfolio': 3, 'celestia': 3, 'aletheia': 3, 'prometheus': 3, 'strategen': 3,
    'prigma': 3, 'athena': 3, 'inps': 3, 'ouranos': 3, 'jwevo': 3, 'gdg': 3, 'mythia': 3,
    # 4: Exercise
    'gym': 4, 'run': 4, 'cardio': 4, 'walk': 4, 'walking': 4, 'swim': 4,
    'elliptical': 4, 'exercise': 4, 'football': 4, 'cycle': 4, 'treadmill': 4, 'dance': 4,
    # 5: Social
    'friends': 5, 'family': 5, 'party': 5, 'social': 5, '603': 5, 'clubsoc': 5,
    'call': 5, 'physoc': 5, 'mathsoc': 5, 'fest': 5, 'club': 5, 'scolding': 5,
    # 6: Rest & Recuperation
    'yt': 6, 'movie': 6, 'movies': 6, 'r&r': 6, 'games': 6, 'tv': 6, 'insta': 6,
    'godofwar': 6, 'odyssey': 6, 'minecraft': 6, 'subnautica': 6, 'theater': 6,
    'theatre': 6, 'crying': 6, 'smogon': 6, 'spiderman': 6, 'chess': 6, 'nytpuzzles': 6, 'lego': 6,
    # 7: Chores
    'cleaning': 7, 'admin': 7, 'shower': 7, 'packing': 7, 'morning': 7, 'setup': 7,
    'ablutions': 7, 'shopping': 7, 'chores': 7, 'organizing': 7, 'evening': 7,
    'journal': 7, 'night': 7, 'dressing': 7, 'cards': 7, 'cooking': 7, 'dailies': 7,
    'diy': 7, 'bake': 7, 'baking': 7, 'decorating': 7, 'drawing': 7, 'mail': 7,
    # 8: Travel
    'metro': 8, 'train': 8, 'flight': 8, 'travel': 8, 'auto': 8, 'audi': 8,
    'trip': 8, 'argo': 8, 'uber': 8, 'obi': 8, 'cab': 8, 'airport': 8, 'car': 8,
    # 9: Miscellaneous
    'meal': 9, 'lunch': 9, 'waiting': 9, 'misc': 9, 'dinner': 9, 'brekkie': 9,
    'snacks': 9, 'coffee': 9, 'snack': 9, 'desert': 9
}

def get_standard_time_label(block_index: int) -> str:
    """Generate time label like '0000 - 0030' for block index 0..47."""
    start_minutes = block_index * 30
    end_minutes = (block_index + 1) * 30
    
    start_h = (start_minutes // 60) % 24
    start_m = start_minutes % 60
    end_h = (end_minutes // 60) % 24
    end_m = end_minutes % 60
    
    return f"{start_h:02d}{start_m:02d} - {end_h:02d}{end_m:02d}"

STANDARD_TIME_LABELS = [get_standard_time_label(i) for i in range(48)]

def parse_entry(entry: str) -> Tuple[int, str]:
    """Parse text entry into primary category code and semicolon-delimited tags."""
    if not entry or not entry.strip():
        return -1, ""
    tags = [m.lower() for m in TAG_REGEX.findall(entry)]
    if not tags:
        return -1, ""
    first_tag = tags[0]
    primary_code = TAG_TO_CATEGORY.get(first_tag, -1)
    return primary_code, ";".join(tags)


# --- Data Engine with In-Memory DataFrame & Atomic Upsert ---
class DataEngine:
    def __init__(self, csv_path: str):
        self.csv_path = csv_path
        self.lock = asyncio.Lock()
        self.df: pd.DataFrame = pd.DataFrame()
        self.load()

    def load(self):
        if os.path.exists(self.csv_path):
            self.df = pd.read_csv(self.csv_path)
            self.df = self.df.dropna(subset=["date", "block_index"])
            self.df["block_index"] = self.df["block_index"].astype(int)
            self.df["primary_category_code"] = self.df["primary_category_code"].fillna(-1).astype(int)
            self.df["entry"] = self.df["entry"].fillna("")
            self.df["all_tags_array"] = self.df["all_tags_array"].fillna("")
        else:
            self.df = pd.DataFrame(columns=[
                "date", "block_index", "time_label", "entry", "primary_category_code", "all_tags_array"
            ])

    def get_blocks_for_date(self, date_str: str) -> List[dict]:
        day_df = self.df[self.df["date"] == date_str]
        existing_blocks = {row["block_index"]: row for _, row in day_df.iterrows()}
        
        result = []
        for i in range(48):
            if i in existing_blocks:
                row = existing_blocks[i]
                tags_str = str(row["all_tags_array"]) if pd.notna(row["all_tags_array"]) else ""
                tags_list = [t for t in tags_str.split(";") if t]
                result.append({
                    "date": date_str,
                    "block_index": i,
                    "time_label": str(row["time_label"]),
                    "entry": str(row["entry"]),
                    "primary_category_code": int(row["primary_category_code"]),
                    "all_tags": tags_list
                })
            else:
                result.append({
                    "date": date_str,
                    "block_index": i,
                    "time_label": STANDARD_TIME_LABELS[i],
                    "entry": "",
                    "primary_category_code": -1,
                    "all_tags": []
                })
        return result

    async def upsert_blocks(self, date_str: str, updates: List[dict]) -> List[dict]:
        async with self.lock:
            updated_blocks = []
            rows_to_update_or_add = {}

            for upd in updates:
                idx = upd["block_index"]
                entry_text = upd["entry"].strip()
                code, tags_str = parse_entry(entry_text)
                time_label = STANDARD_TIME_LABELS[idx] if 0 <= idx < 48 else f"Block {idx}"
                rows_to_update_or_add[idx] = {
                    "date": date_str,
                    "block_index": idx,
                    "time_label": time_label,
                    "entry": entry_text,
                    "primary_category_code": code,
                    "all_tags_array": tags_str
                }
                updated_blocks.append({
                    "date": date_str,
                    "block_index": idx,
                    "time_label": time_label,
                    "entry": entry_text,
                    "primary_category_code": code,
                    "all_tags": [t for t in tags_str.split(";") if t]
                })

            # In-memory dataframe update
            for idx, row_dict in rows_to_update_or_add.items():
                mask = (self.df["date"] == date_str) & (self.df["block_index"] == idx)
                if mask.any():
                    self.df.loc[mask, ["entry", "primary_category_code", "all_tags_array"]] = [
                        row_dict["entry"], row_dict["primary_category_code"], row_dict["all_tags_array"]
                    ]
                else:
                    new_row_df = pd.DataFrame([row_dict])
                    self.df = pd.concat([self.df, new_row_df], ignore_index=True)

            # Sort by date and block_index
            self.df["block_index"] = self.df["block_index"].astype(int)
            self.df = self.df.sort_values(by=["date", "block_index"]).reset_index(drop=True)

            # Atomic file save using temp file
            temp_path = self.csv_path + ".tmp"
            self.df.to_csv(temp_path, index=False, quoting=csv.QUOTE_MINIMAL)
            os.replace(temp_path, self.csv_path)

            return updated_blocks

    def search(self, tag: Optional[str] = None, category: Optional[int] = None,
               start_date: Optional[str] = None, end_date: Optional[str] = None,
               query: Optional[str] = None) -> dict:
        filtered = self.df.copy()
        
        if start_date:
            filtered = filtered[filtered["date"] >= start_date]
        if end_date:
            filtered = filtered[filtered["date"] <= end_date]
        if category is not None:
            filtered = filtered[filtered["primary_category_code"] == category]
        if tag:
            clean_tag = tag.lstrip("#").lower()
            filtered = filtered[filtered["all_tags_array"].str.contains(r'(?:^|;)' + re.escape(clean_tag) + r'(?:;|$)', na=False)]
        if query:
            filtered = filtered[filtered["entry"].str.contains(re.escape(query), case=False, na=False)]

        total_blocks = len(filtered)
        total_hours = total_blocks * 0.5

        records = filtered.to_dict(orient="records")
        return {
            "total_blocks": total_blocks,
            "total_hours": total_hours,
            "count": total_blocks,
            "results": records
        }


# --- Debounced Background Git Auto-Save Worker ---
class GitAutoSaver:
    def __init__(self, repo_dir: str, debounce_seconds: float = 5.0):
        self.repo_dir = repo_dir
        self.debounce_seconds = debounce_seconds
        self._timer_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
        self.status = "idle"
        self.last_sync_time: Optional[str] = None
        self.last_error: Optional[str] = None

    def schedule_sync(self):
        self.status = "pending"
        if self._timer_task and not self._timer_task.done():
            self._timer_task.cancel()
        self._timer_task = asyncio.create_task(self._debounced_wait_and_sync())

    async def _debounced_wait_and_sync(self):
        try:
            await asyncio.sleep(self.debounce_seconds)
            await self._execute_git_sync()
        except asyncio.CancelledError:
            pass

    async def _execute_git_sync(self):
        async with self._lock:
            self.status = "syncing"
            success, err_msg = await asyncio.to_thread(self._sync_git_worker)
            if success:
                self.status = "synced"
                self.last_sync_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.last_error = None
            else:
                self.status = "error"
                self.last_error = err_msg or "Git sync error"

    def _sync_git_worker(self) -> Tuple[bool, Optional[str]]:
        """Synchronous Git sync execution run inside background thread pool."""
        try:
            # 1. Stage time_logs.csv
            r_add = subprocess.run(
                ["git", "add", "time_logs.csv"],
                cwd=self.repo_dir,
                capture_output=True,
                text=True
            )
            if r_add.returncode != 0:
                return False, f"Git add error: {r_add.stderr.strip() or r_add.stdout.strip()}"

            # 2. Check for staged changes
            r_diff = subprocess.run(
                ["git", "diff", "--cached", "--quiet"],
                cwd=self.repo_dir
            )
            if r_diff.returncode == 0:
                # Nothing new to commit, check if local commits exist that need push
                r_status = subprocess.run(
                    ["git", "status", "-sb"],
                    cwd=self.repo_dir,
                    capture_output=True,
                    text=True
                )
                if "ahead" not in r_status.stdout:
                    return True, None

            else:
                # 3. Commit staged changes
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                commit_msg = f"Auto-save: {timestamp}"
                r_commit = subprocess.run(
                    ["git", "commit", "-m", commit_msg],
                    cwd=self.repo_dir,
                    capture_output=True,
                    text=True
                )
                if r_commit.returncode != 0:
                    return False, f"Git commit error: {r_commit.stderr.strip() or r_commit.stdout.strip()}"

            # 4. Push to remote origin main
            r_push = subprocess.run(
                ["git", "push", "origin", "main"],
                cwd=self.repo_dir,
                capture_output=True,
                text=True
            )
            if r_push.returncode != 0:
                err_text = r_push.stderr.strip() or r_push.stdout.strip()
                return False, f"Git push error: {err_text}"

            return True, None

        except Exception as e:
            return False, f"Sync exception: {str(e)}"


# --- Debounced Seaborn Heatmap Generator ---
class HeatmapGenerator:
    def __init__(self, data_engine: DataEngine, output_path: str, debounce_seconds: float = 2.0):
        self.data_engine = data_engine
        self.output_path = output_path
        self.debounce_seconds = debounce_seconds
        self._timer_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
        self.last_generated_time: Optional[str] = None
        self.version = 0

    def schedule_render(self):
        if self._timer_task and not self._timer_task.done():
            self._timer_task.cancel()
        self._timer_task = asyncio.create_task(self._debounced_wait_and_render())

    async def _debounced_wait_and_render(self):
        try:
            await asyncio.sleep(self.debounce_seconds)
            await self.render()
        except asyncio.CancelledError:
            pass

    async def render(self):
        async with self._lock:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self._generate_png)
            self.last_generated_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.version += 1

    def _generate_png(self):
        df = self.data_engine.df.copy()
        if df.empty:
            return

        pivot_df = df.pivot(index="date", columns="block_index", values="primary_category_code")
        # Ensure all 48 block columns exist
        for i in range(48):
            if i not in pivot_df.columns:
                pivot_df[i] = -1
        pivot_df = pivot_df[sorted(pivot_df.columns)]
        # Sort dates: oldest top, newest bottom
        pivot_df = pivot_df.sort_index()

        mnemosyne_palette = {
            -1: "#ff0000", # Unmatched / Error (Red)
             0: "#1a237e", # Sleep (Deep Blue)
             1: "#e65100", # Study (Dark Orange)
             2: "#fbc02d", # School (Yellow)
             3: "#4a148c", # Projects (Deep Purple)
             4: "#1b5e20", # Exercise (Dark Green)
             5: "#e91e63", # Social (Pink)
             6: "#03a9f4", # Rest & Recuperation (Light Blue)
             7: "#795548", # Chores (Brown)
             8: "#009688", # Travel (Teal)
             9: "#9e9e9e"  # Miscellaneous (Grey)
        }

        sorted_keys = sorted(mnemosyne_palette.keys())
        cmap = mcolors.ListedColormap([mnemosyne_palette[k] for k in sorted_keys])
        bounds = [k - 0.5 for k in sorted_keys] + [sorted_keys[-1] + 0.5]
        norm = mcolors.BoundaryNorm(bounds, cmap.N)

        total_days = len(pivot_df)
        calc_height = max(10, min(80, total_days * 0.12))

        fig, ax = plt.subplots(figsize=(16, calc_height), facecolor="#1a1b26")
        ax.set_facecolor("#1a1b26")

        sns.heatmap(
            pivot_df,
            cmap=cmap,
            norm=norm,
            cbar=False,
            ax=ax,
            linewidths=0.0,
            rasterized=True
        )

        ax.tick_params(colors="#c0caf5", labelsize=8, left=True, bottom=True)
        ax.set_title("Mnemosyne Longitudinal Heatmap", color="#c0caf5", fontsize=15, pad=16, weight="bold")
        ax.set_xlabel("Time Block (30-min)", color="#a9b1d6", fontsize=11, labelpad=10)
        ax.set_ylabel("Date (Oldest Top → Newest Bottom)", color="#a9b1d6", fontsize=11, labelpad=10)

        # Simplify x-axis tick labels to every 4 blocks (every 2 hours)
        step = 4
        x_ticks = list(range(0, 48, step))
        x_labels = [f"{i//2:02d}:00" for i in x_ticks]
        ax.set_xticks([x + 0.5 for x in x_ticks])
        ax.set_xticklabels(x_labels, rotation=0, color="#a9b1d6")

        # Simplify y-axis tick labels if too many days
        y_step = max(1, total_days // 40)
        y_ticks = list(range(0, total_days, y_step))
        y_labels = [pivot_df.index[i] for i in y_ticks]
        ax.set_yticks([y + 0.5 for y in y_ticks])
        ax.set_yticklabels(y_labels, rotation=0, color="#a9b1d6")

        plt.tight_layout()
        os.makedirs(os.path.dirname(self.output_path), exist_ok=True)
        temp_img_path = self.output_path + ".tmp.png"
        fig.savefig(temp_img_path, dpi=110, facecolor=fig.get_facecolor(), edgecolor="none")
        plt.close(fig)
        os.replace(temp_img_path, self.output_path)


from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initial heatmap generation if not already rendered
    if not os.path.exists(HEATMAP_PATH) and not data_engine.df.empty:
        asyncio.create_task(heatmap_gen.render())
    yield

# --- FastAPI Application ---
app = FastAPI(title="Project Mnemosyne v2", version="2.0.0", lifespan=lifespan)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

data_engine = DataEngine(CSV_PATH)
git_saver = GitAutoSaver(BASE_DIR, debounce_seconds=5.0)
heatmap_gen = HeatmapGenerator(data_engine, HEATMAP_PATH, debounce_seconds=2.0)

# Mount static folder
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# --- Request Models ---
class BlockUpdate(BaseModel):
    block_index: int
    entry: str

class BatchUpdateRequest(BaseModel):
    date: str
    updates: List[BlockUpdate]


# --- API Routes ---
@app.get("/")
def get_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "Project Mnemosyne v2 API is running. static/index.html not found."}

@app.get("/api/blocks")
def get_blocks(date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$")):
    blocks = data_engine.get_blocks_for_date(date)
    return {
        "date": date,
        "blocks": blocks
    }

@app.post("/api/blocks")
async def upsert_blocks(payload: BatchUpdateRequest):
    updates = [u.model_dump() for u in payload.updates]
    updated = await data_engine.upsert_blocks(payload.date, updates)
    
    # Trigger debounced background tasks
    git_saver.schedule_sync()
    heatmap_gen.schedule_render()

    return {
        "status": "success",
        "date": payload.date,
        "updated_count": len(updated),
        "blocks": updated
    }

@app.get("/api/heatmap")
def get_heatmap():
    if not os.path.exists(HEATMAP_PATH):
        # Generate synchronously if missing
        heatmap_gen._generate_png()
    if os.path.exists(HEATMAP_PATH):
        return FileResponse(
            HEATMAP_PATH,
            media_type="image/png",
            headers={
                "Cache-Control": "no-cache, must-revalidate",
                "X-Heatmap-Version": str(heatmap_gen.version)
            }
        )
    raise HTTPException(status_code=404, detail="Heatmap could not be generated yet.")

@app.get("/api/heatmap/status")
def get_heatmap_status():
    return {
        "version": heatmap_gen.version,
        "last_generated_time": heatmap_gen.last_generated_time
    }

@app.get("/api/git/status")
def get_git_status():
    return {
        "status": git_saver.status,
        "last_sync_time": git_saver.last_sync_time,
        "last_error": git_saver.last_error
    }

@app.post("/api/git/sync")
async def trigger_git_sync():
    await git_saver._execute_git_sync()
    return {
        "status": git_saver.status,
        "last_sync_time": git_saver.last_sync_time,
        "last_error": git_saver.last_error
    }

@app.get("/api/categories")
def get_categories():
    return {
        "categories": CATEGORY_INFO,
        "tags_mapping_sample": {k: v for i, (k, v) in enumerate(TAG_TO_CATEGORY.items()) if i < 30}
    }

@app.get("/analytics/search")
def analytics_search(
    tag: Optional[str] = Query(None, description="Search by tag, e.g. cs, math, odyssey"),
    category: Optional[int] = Query(None, description="Filter by category code (0-9, -1)"),
    start_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    q: Optional[str] = Query(None, description="Full text entry search")
):
    return data_engine.search(
        tag=tag,
        category=category,
        start_date=start_date,
        end_date=end_date,
        query=q
    )
