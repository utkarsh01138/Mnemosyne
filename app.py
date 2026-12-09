import asyncio
import collections
import csv
import datetime
import io
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple

# Configure Matplotlib cache directory in temp directory
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mnemosyne_mpl"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from fastapi import FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from plugins.manager import PluginManager


def get_bundle_dir() -> str:
    """Return read-only bundled assets root (PyInstaller _MEIPASS or repo root)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def get_default_data_dir(bundle_dir: str) -> str:
    """Resolve persistent writable user data directory across dev and frozen builds."""
    env_dir = os.environ.get("MNEMOSYNE_DATA_DIR", "").strip()
    if env_dir:
        return os.path.abspath(env_dir)
    if not getattr(sys, "frozen", False):
        return os.path.join(bundle_dir, "data")
    system = platform.system()
    if system == "Windows":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        return os.path.join(base, "Mnemosyne", "data")
    if system == "Darwin":
        return os.path.join(os.path.expanduser("~/Library/Application Support"), "Mnemosyne", "data")
    xdg = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(xdg, "mnemosyne", "data")


BASE_DIR = get_bundle_dir()
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

STATIC_DIR = os.path.join(BASE_DIR, "static")
DEFAULTS_DIR = os.path.join(BASE_DIR, "defaults")
DATA_DIR = get_default_data_dir(BASE_DIR)

APP_VERSION = "2.7.0"
CSV_PATH = os.path.join(DATA_DIR, "time_logs.csv")
HEATMAP_PATH = os.path.join(DATA_DIR, "heatmap.png")
TAGS_CUSTOM_FILE = os.path.join(DATA_DIR, "tags_custom.json")
HEADLINES_FILE = os.path.join(DATA_DIR, "headlines.json")
COURSE_TARGETS_FILE = os.path.join(DATA_DIR, "course_targets.json")
CATEGORIES_FILE = os.path.join(DATA_DIR, "categories.json")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
BACKUPS_DIR = os.path.join(DATA_DIR, "backups")


def ensure_data_initialized():
    """Ensure data/ directory exists and seed initial files from defaults/ if missing."""
    os.makedirs(DATA_DIR, exist_ok=True)
    
    # 1. Config file
    if not os.path.exists(CONFIG_FILE):
        cfg_sample = os.path.join(DEFAULTS_DIR, "config.sample.json")
        if os.path.exists(cfg_sample):
            try:
                shutil.copyfile(cfg_sample, CONFIG_FILE)
            except Exception as e:
                print(f"Warning: could not seed config.json: {e}")
        else:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"obsidian_vault_dir": "", "obsidian_sync_enabled": False, "git_sync_enabled": False}, f, indent=2)

    # 2. time_logs.csv
    if not os.path.exists(CSV_PATH):
        sample_csv = os.path.join(DEFAULTS_DIR, "time_logs.sample.csv")
        if os.path.exists(sample_csv):
            shutil.copyfile(sample_csv, CSV_PATH)
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8-sig") as f:
                    cfg = json.load(f)
                if isinstance(cfg, dict):
                    cfg["is_sample_data"] = True
                    tmp_cfg = CONFIG_FILE + ".tmp"
                    with open(tmp_cfg, "w", encoding="utf-8") as f:
                        json.dump(cfg, f, indent=2, ensure_ascii=False)
                    os.replace(tmp_cfg, CONFIG_FILE)
            except Exception as e:
                print(f"Warning: could not mark is_sample_data in config.json: {e}")

    # 3. headlines.json
    if not os.path.exists(HEADLINES_FILE):
        sample_hl = os.path.join(DEFAULTS_DIR, "headlines.sample.json")
        if os.path.exists(sample_hl):
            shutil.copyfile(sample_hl, HEADLINES_FILE)

    # 4. tags_custom.json
    if not os.path.exists(TAGS_CUSTOM_FILE):
        sample_tags = os.path.join(DEFAULTS_DIR, "tags_default.json")
        if os.path.exists(sample_tags):
            shutil.copyfile(sample_tags, TAGS_CUSTOM_FILE)

    # 5. course_targets.json
    if not os.path.exists(COURSE_TARGETS_FILE):
        sample_ct = os.path.join(DEFAULTS_DIR, "course_targets.sample.json")
        if os.path.exists(sample_ct):
            shutil.copyfile(sample_ct, COURSE_TARGETS_FILE)

    # 6. categories.json
    if not os.path.exists(CATEGORIES_FILE):
        sample_cats = os.path.join(DEFAULTS_DIR, "categories.sample.json")
        if os.path.exists(sample_cats):
            shutil.copyfile(sample_cats, CATEGORIES_FILE)


ensure_data_initialized()


def load_config() -> dict:
    """Load runtime configuration from data/config.json with idempotent default migration."""
    ensure_data_initialized()
    sample_defaults = {}
    cfg_sample = os.path.join(DEFAULTS_DIR, "config.sample.json")
    if os.path.exists(cfg_sample):
        try:
            with open(cfg_sample, "r", encoding="utf-8-sig") as f:
                loaded_sample = json.load(f)
                if isinstance(loaded_sample, dict):
                    sample_defaults = loaded_sample
        except Exception:
            pass

    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    # Non-destructive merge of missing keys from config.sample.json
                    for k, v in sample_defaults.items():
                        if k not in data:
                            data[k] = v
                    # Ensure plugin keys exist
                    if "enabled_plugins" not in data:
                        enabled = []
                        if data.get("obsidian_sync_enabled", False):
                            enabled.append("obsidian_sync")
                        if data.get("git_sync_enabled", False):
                            enabled.append("git_sync")
                        data["enabled_plugins"] = enabled
                    if "plugin_settings" not in data:
                        data["plugin_settings"] = {}
                    return data
        except Exception as e:
            print(f"Warning: could not read {CONFIG_FILE}: {e}")
    return {
        "obsidian_vault_dir": "",
        "obsidian_sync_enabled": False,
        "git_sync_enabled": False,
        "enabled_plugins": ["obsidian_sync"],
        "plugin_settings": {},
        **sample_defaults
    }


def save_config(cfg: dict):
    """Atomically save runtime configuration to data/config.json."""
    os.makedirs(DATA_DIR, exist_ok=True)
    temp_file = CONFIG_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(temp_file, CONFIG_FILE)


# --- Constants & Taxonomy ---
TAG_REGEX = re.compile(r'#([a-zA-Z0-9_&]+)')

DEFAULT_CATEGORY_INFO = {
    -2: {"name": "Unfilled", "color": "#16161e", "emoji": "⬜", "description": "Empty / Unfilled Block"},
    -1: {"name": "Unmatched", "color": "#ff4d6d", "emoji": "❓", "description": "Untagged text or unrecognized hashtag"},
     0: {"name": "Sleep", "color": "#1a237e", "emoji": "🌙", "description": "Sleep, nap, rested"},
     1: {"name": "Study", "color": "#e65100", "emoji": "📚", "description": "Academics, prep, self-study"},
     2: {"name": "School", "color": "#fbc02d", "emoji": "🏫", "description": "Classes, exams, college, lectures"},
     3: {"name": "Projects", "color": "#4a148c", "emoji": "💻", "description": "Coding, builds, writing, research"},
     4: {"name": "Exercise", "color": "#1b5e20", "emoji": "🏃", "description": "Gym, run, walk, workout"},
     5: {"name": "Social", "color": "#e91e63", "emoji": "💬", "description": "Friends, family, gatherings, calls"},
     6: {"name": "Rest & Recuperation", "color": "#03a9f4", "emoji": "🛋️", "description": "Media, games, shows, recharge"},
     7: {"name": "Chores", "color": "#795548", "emoji": "🧹", "description": "Maintenance, cleaning, personal admin"},
     8: {"name": "Travel", "color": "#009688", "emoji": "🚆", "description": "Transit, commute, flights, trips"},
     9: {"name": "Miscellaneous", "color": "#9e9e9e", "emoji": "📦", "description": "Meals, waiting, routine"}
}


def load_categories() -> Dict[int, dict]:
    """Load category metadata dynamically from data/categories.json with fallback."""
    if os.path.exists(CATEGORIES_FILE):
        try:
            with open(CATEGORIES_FILE, "r", encoding="utf-8-sig") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                loaded: Dict[int, dict] = {}
                for k, v in raw.items():
                    if isinstance(v, dict):
                        code = int(k)
                        loaded[code] = {
                            "name": str(v.get("name", f"Category {code}")),
                            "color": str(v.get("color", "#9e9e9e")),
                            "emoji": str(v.get("emoji", v.get("icon", "🏷️"))),
                            "description": str(v.get("description", "")),
                        }
                # Ensure system codes -2, -1, 0 always exist
                for sys_code in (-2, -1, 0):
                    if sys_code not in loaded:
                        loaded[sys_code] = dict(DEFAULT_CATEGORY_INFO[sys_code])
                return loaded
        except Exception as e:
            print(f"Warning: could not read {CATEGORIES_FILE}: {e}")
    return {k: dict(v) for k, v in DEFAULT_CATEGORY_INFO.items()}


def save_categories(cats: Dict[int, dict]) -> None:
    """Atomically persist category metadata to data/categories.json."""
    os.makedirs(DATA_DIR, exist_ok=True)
    serializable = {str(k): v for k, v in sorted(cats.items(), key=lambda x: x[0])}
    tmp = CATEGORIES_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(serializable, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CATEGORIES_FILE)


CATEGORY_INFO: Dict[int, dict] = load_categories()

DEFAULT_PALETTE = {
    -2: "#1a1b26", # Unfilled / Blank (matches canvas background)
    -1: "#565f89", # Unmatched text (soft neutral slate, NOT red)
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

THEME_HEATMAP_STYLES = {
    "tokyo-night": {
        "name": "Tokyo Midnight (Classic)",
        "bg": "#1a1b26",
        "text": "#c0caf5",
        "subtext": "#a9b1d6",
        "dim": "#1e2030",
        "line": "#1a1b26",
        "unfilled": "#16161e",
        "unmatched": "#565f89",
        "palette": {
            -2: "#16161e",
            -1: "#565f89",
             0: "#3d59a1", # Sleep (Deep Indigo)
             1: "#ff9e64", # Study (Warm Orange)
             2: "#e0af68", # School (Warm Gold)
             3: "#bb9af7", # Projects (Lavender Purple)
             4: "#9ece6a", # Exercise (Crisp Green)
             5: "#f7768e", # Social (Rose Coral)
             6: "#7dcfff", # Rest & Recuperation (Light Sky Blue)
             7: "#cfc9c2", # Chores (Warm Sand Grey)
             8: "#2ac3de", # Travel (Aqua Cyan)
             9: "#7aa2f7"  # Miscellaneous (Tokyo Blue)
        }
    },
    "catppuccin": {
        "name": "Catppuccin Pastel (Anti-Clutter)",
        "bg": "#1e1e2e",
        "text": "#cdd6f4",
        "subtext": "#a6adc8",
        "dim": "#313244",
        "line": "#1e1e2e",
        "unfilled": "#181825",
        "unmatched": "#6c7086",
        "palette": {
            -2: "#181825",
            -1: "#6c7086",
             0: "#89b4fa", # Sleep (Soft Blue)
             1: "#fab387", # Study (Pastel Peach)
             2: "#f9e2af", # School (Cream Yellow)
             3: "#cba6f7", # Projects (Mauve Lavender)
             4: "#a6e3a1", # Exercise (Pastel Sage Green)
             5: "#f38ba8", # Social (Flamingo Rose)
             6: "#89dceb", # Rest & Recuperation (Sky Cyan)
             7: "#eba0ac", # Chores (Soft Terracotta)
             8: "#94e2d5", # Travel (Mint Teal)
             9: "#b4befe"  # Miscellaneous (Lavender Periwinkle)
        }
    },
    "nordic-frost": {
        "name": "Nordic Frost (Cool Arctic)",
        "bg": "#242933",
        "text": "#eceff4",
        "subtext": "#d8dee9",
        "dim": "#2e3440",
        "line": "#242933",
        "unfilled": "#1d212a",
        "unmatched": "#4c566a",
        "palette": {
            -2: "#1d212a",
            -1: "#4c566a",
             0: "#5e81ac", # Sleep (Glacier Deep Blue)
             1: "#d08770", # Study (Nordic Rust)
             2: "#ebcb8b", # School (Aurora Sand Yellow)
             3: "#b48ead", # Projects (Aurora Muted Purple)
             4: "#a3be8c", # Exercise (Boreal Pine Green)
             5: "#bf616a", # Social (Nordic Coral Red)
             6: "#88c0d0", # Rest & Recuperation (Frost Cyan)
             7: "#81a1c1", # Chores (Arctic Slate Blue)
             8: "#8fbcbb", # Travel (Seafoam Frost)
             9: "#e5e9f0"  # Miscellaneous (Polar Mist)
        }
    },
    "cyberpunk": {
        "name": "Cyberpunk Neon (High-Vis)",
        "bg": "#08080f",
        "text": "#00e5ff",
        "subtext": "#a0a5cc",
        "dim": "#121324",
        "line": "#08080f",
        "unfilled": "#0d0e17",
        "unmatched": "#414868",
        "palette": {
            -2: "#0d0e17",
            -1: "#414868",
             0: "#2e1065", # Sleep (Deep Ultraviolet)
             1: "#ff6b00", # Study (Electric Amber)
             2: "#ffd600", # School (Laser Yellow)
             3: "#a855f7", # Projects (Neon Violet)
             4: "#00e676", # Exercise (Acid Lime)
             5: "#ff007f", # Social (Hot Magenta)
             6: "#00e5ff", # Rest & Recuperation (Tron Cyan)
             7: "#ff5252", # Chores (Crimson Laser)
             8: "#05ffa1", # Travel (Matrix Mint)
             9: "#7000ff"  # Miscellaneous (Cyber Indigo)
        }
    },
    "warm-earth": {
        "name": "Warm Earth (Organic Autumn)",
        "bg": "#1f1a17",
        "text": "#f7eedd",
        "subtext": "#c4b5a5",
        "dim": "#2b231e",
        "line": "#1f1a17",
        "unfilled": "#181412",
        "unmatched": "#5c4d44",
        "palette": {
            -2: "#181412",
            -1: "#5c4d44",
             0: "#3c4858", # Sleep (Muted Slate Earth)
             1: "#dd6b20", # Study (Burnt Terracotta)
             2: "#d69e2e", # School (Warm Ochre)
             3: "#805ad5", # Projects (Plum Fig)
             4: "#38a169", # Exercise (Forest Moss)
             5: "#c53030", # Social (Clay Red)
             6: "#319795", # Rest & Recuperation (Deep Sage)
             7: "#b7791f", # Chores (Amber Wood)
             8: "#4fd1c5", # Travel (Mineral Teal)
             9: "#a0aec0"  # Miscellaneous (River Stone)
        }
    },
    "monochrome": {
        "name": "Monochrome (Minimalist Slate)",
        "bg": "#121212",
        "text": "#f1f5f9",
        "subtext": "#94a3b8",
        "dim": "#1e1e1e",
        "line": "#121212",
        "unfilled": "#0a0a0a",
        "unmatched": "#333333",
        "palette": {
            -2: "#0a0a0a",
            -1: "#333333",
             0: "#27272a", # Sleep (Deep Charcoal)
             1: "#e2e8f0", # Study (Bright Platinum)
             2: "#cbd5e1", # School (Light Silver)
             3: "#94a3b8", # Projects (Medium Slate)
             4: "#64748b", # Exercise (Steel)
             5: "#ffffff", # Social (Pure White)
             6: "#475569", # Rest & Recuperation (Cool Slate)
             7: "#3f3f46", # Chores (Deep Zinc)
             8: "#78716c", # Travel (Warm Stone)
             9: "#52525b"  # Miscellaneous (Zinc Grey)
        }
    },
    "abyss-ocean": {
        "name": "Abyss Ocean (Deep Marine)",
        "bg": "#030c16",
        "text": "#80a4db",
        "subtext": "#5e84be",
        "dim": "#071a2e",
        "line": "#030c16",
        "unfilled": "#02070d",
        "unmatched": "#1f385c",
        "palette": {
            -2: "#02070d",
            -1: "#1f385c",
             0: "#0f2b48", # Sleep (Mariana Depth)
             1: "#ff9f43", # Study (Sunken Coral)
             2: "#fed330", # School (Bioluminescent Gold)
             3: "#8854d0", # Projects (Sea Urchin Violet)
             4: "#20bf6b", # Exercise (Emerald Kelp)
             5: "#eb3b5a", # Social (Anemone Red)
             6: "#0fb9b1", # Rest & Recuperation (Lagoon Cyan)
             7: "#4b6584", # Chores (Dolphin Slate)
             8: "#45aaf2", # Travel (Surface Azure)
             9: "#778ca3"  # Miscellaneous (Sea Mist)
        }
    },
    "ayu-dark": {
        "name": "Ayu Dark",
        "bg": "#0b0e14",
        "text": "#e6e1cf",
        "subtext": "#8c9099",
        "dim": "#141923",
        "line": "#0b0e14",
        "unfilled": "#07090d",
        "unmatched": "#5c6773",
        "palette": {
            -2: "#07090d",
            -1: "#5c6773",
             0: "#364f6b",
             1: "#ff8f40",
             2: "#ffb454",
             3: "#d2a6ff",
             4: "#aad94c",
             5: "#f07178",
             6: "#59c2ff",
             7: "#c2b092",
             8: "#95e6cb",
             9: "#b8cfe6"
        }
    },
    "github-dark": {
        "name": "GitHub Dark",
        "bg": "#0d1117",
        "text": "#c9d1d9",
        "subtext": "#8b949e",
        "dim": "#21262d",
        "line": "#0d1117",
        "unfilled": "#05070a",
        "unmatched": "#484f58",
        "palette": {
            -2: "#05070a",
            -1: "#484f58",
             0: "#1f6feb",
             1: "#db6d28",
             2: "#d29922",
             3: "#bc8cff",
             4: "#2ea043",
             5: "#f85149",
             6: "#58a6ff",
             7: "#8b949e",
             8: "#39c5bb",
             9: "#a5d6ff"
        }
    },
    "abyss": {
        "name": "Abyss",
        "bg": "#000c18",
        "text": "#80a4db",
        "subtext": "#5e84be",
        "dim": "#051525",
        "line": "#000c18",
        "unfilled": "#000810",
        "unmatched": "#1f385c",
        "palette": {
            -2: "#000810",
            -1: "#1f385c",
             0: "#0f2b48",
             1: "#ff9f43",
             2: "#fed330",
             3: "#8854d0",
             4: "#20bf6b",
             5: "#eb3b5a",
             6: "#0fb9b1",
             7: "#4b6584",
             8: "#45aaf2",
             9: "#778ca3"
        }
    },
    "black-ocean": {
        "name": "Black Ocean",
        "bg": "#000000",
        "text": "#e2f1f8",
        "subtext": "#90afc5",
        "dim": "#121820",
        "line": "#000000",
        "unfilled": "#000000",
        "unmatched": "#405060",
        "palette": {
            -2: "#000000",
            -1: "#405060",
             0: "#1a365d",
             1: "#dd6b20",
             2: "#d69e2e",
             3: "#6b46c1",
             4: "#2f855a",
             5: "#e53e3e",
             6: "#319795",
             7: "#718096",
             8: "#3182ce",
             9: "#a0aec0"
        }
    }
}

TAG_TO_CATEGORY: Dict[str, int] = {
    # 0: Sleep
    'sleep': 0, 'asleep': 0, 'nap': 0,
    # 1: Study
    'math': 1, 'phy': 1, 'physics': 1, 'cs': 1, 'study': 1, 'chem': 1, 'chemistry': 1,
    'eng': 1, 'english': 1, 'notes': 1, 'reading': 1, 'quiz': 1, 'interview': 1, 'duolingo': 1,
    # 2: School
    'college': 2, 'exams': 2, 'exam': 2, 'uni': 2, 'practicals': 2,
    'orientation': 2, 'seminar': 2, 'lecture': 2,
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

CANONICAL_TAG_TO_CATEGORY: Dict[str, int] = dict(TAG_TO_CATEGORY)

def load_custom_tags() -> Dict[str, int]:
    """Load user-defined and overridden tag mappings from tags_custom.json."""
    if os.path.exists(TAGS_CUSTOM_FILE):
        try:
            with open(TAGS_CUSTOM_FILE, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return {str(k).lower(): int(v) for k, v in data.items()}
        except Exception as e:
            print(f"Warning: could not read {TAGS_CUSTOM_FILE}: {e}")
    return {}

def save_custom_tags(custom_tags: Dict[str, int]):
    """Save user-defined and overridden tag mappings to tags_custom.json."""
    try:
        temp_file = TAGS_CUSTOM_FILE + ".tmp"
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(custom_tags, f, indent=2)
        os.replace(temp_file, TAGS_CUSTOM_FILE)
    except Exception as e:
        print(f"Error saving custom tags: {e}")

# Apply custom tag additions and overrides
TAG_TO_CATEGORY.update(load_custom_tags())

def load_headlines() -> Dict[str, str]:
    """Load daily narrative headlines from headlines.json."""
    if os.path.exists(HEADLINES_FILE):
        try:
            with open(HEADLINES_FILE, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return {str(k): str(v) for k, v in data.items()}
        except Exception as e:
            print(f"Warning: could not read {HEADLINES_FILE}: {e}")
    return {}

def save_headlines(headlines: Dict[str, str]):
    """Save daily narrative headlines to headlines.json."""
    try:
        temp_file = HEADLINES_FILE + ".tmp"
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(headlines, f, indent=2, ensure_ascii=False)
        os.replace(temp_file, HEADLINES_FILE)
    except Exception as e:
        print(f"Error saving headlines: {e}")

def load_course_targets() -> Dict[str, float]:
    """Load weekly target hours per course/tag from course_targets.json."""
    if os.path.exists(COURSE_TARGETS_FILE):
        try:
            with open(COURSE_TARGETS_FILE, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return {str(k): float(v) for k, v in data.items()}
        except Exception as e:
            print(f"Warning: could not read {COURSE_TARGETS_FILE}: {e}")
    return {}

def save_course_targets(targets: Dict[str, float]):
    """Save weekly target hours per course/tag to course_targets.json."""
    try:
        temp_file = COURSE_TARGETS_FILE + ".tmp"
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(targets, f, indent=2, ensure_ascii=False)
        os.replace(temp_file, COURSE_TARGETS_FILE)
    except Exception as e:
        print(f"Error saving course targets: {e}")

def get_obsidian_journal_filename(dt: datetime.date) -> str:
    """Format filename matching user's Obsidian 07_Journals pattern: YYYY.MM.DD, Ddd, Mmmmm D[st|nd|rd|th].md."""
    day = dt.day
    if 11 <= (day % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{dt.strftime('%Y.%m.%d')}, {dt.strftime('%a')}, {dt.strftime('%B')} {day}{suffix}.md"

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
        return -2, ""  # -2 = Unfilled / Empty Block
    tags = [m.lower() for m in TAG_REGEX.findall(entry)]
    if not tags:
        return -1, ""  # -1 = General text with no recognized tag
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
            self.df["entry"] = self.df["entry"].fillna("")
            self.df["all_tags_array"] = self.df["all_tags_array"].fillna("")
            
            # Identify empty entries and map them to -2 (unfilled)
            empty_mask = self.df["entry"].astype(str).str.strip() == ""
            self.df["primary_category_code"] = self.df["primary_category_code"].fillna(-2).astype(int)
            self.df.loc[empty_mask, "primary_category_code"] = -2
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
                entry_str = str(row["entry"]) if pd.notna(row["entry"]) else ""
                tags_str = str(row["all_tags_array"]) if pd.notna(row["all_tags_array"]) else ""
                tags_list = [t for t in tags_str.split(";") if t]
                primary_code = int(row["primary_category_code"])

                result.append({
                    "date": date_str,
                    "block_index": i,
                    "time_label": str(row["time_label"]),
                    "entry": entry_str,
                    "primary_category_code": primary_code,
                    "all_tags": tags_list,
                })
            else:
                result.append({
                    "date": date_str,
                    "block_index": i,
                    "time_label": STANDARD_TIME_LABELS[i],
                    "entry": "",
                    "primary_category_code": -2,
                    "all_tags": [],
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

    def get_week_matrix(self, date_str: str, view_mode: str = "7d") -> dict:
        try:
            dt = datetime.date.fromisoformat(date_str)
        except Exception:
            dt = datetime.date.today()

        date_list: List[datetime.date] = []
        if view_mode == "4w":
            date_list = [dt - datetime.timedelta(days=27 - i) for i in range(28)]
            view_title = "4 Weeks"
        elif view_mode == "12w":
            date_list = [dt - datetime.timedelta(days=83 - i) for i in range(84)]
            view_title = "12 Weeks"
        else:  # "7d" (or legacy "rolling7"/"calendar")
            date_list = [dt - datetime.timedelta(days=6 - i) for i in range(7)]
            view_title = "7 Days"

        headlines_map = load_headlines()
        days_data = []
        for d_dt in date_list:
            d_str = d_dt.isoformat()
            blocks = self.get_blocks_for_date(d_str)
            filled_count = len([b for b in blocks if b["entry"] and b["entry"].strip()])
            days_data.append({
                "date": d_str,
                "weekday": d_dt.strftime("%A"),
                "weekday_short": d_dt.strftime("%a"),
                "headline": headlines_map.get(d_str, ""),
                "is_target": (d_str == date_str),
                "is_today": (d_str == datetime.date.today().isoformat()),
                "total_hours": filled_count * 0.5,
                "blocks": blocks
            })

        range_label = f"{view_title}: {date_list[0].strftime('%b %d')} → {date_list[-1].strftime('%b %d, %Y')}"
        return {
            "view_mode": view_mode,
            "range_label": range_label,
            "week_start": date_list[0].isoformat(),
            "week_end": date_list[-1].isoformat(),
            "target_date": date_str,
            "days": days_data
        }

    def get_last_week_comparison(self, date_str: str) -> dict:
        try:
            dt = datetime.date.fromisoformat(date_str)
        except Exception:
            dt = datetime.date.today()
        last_week_dt = dt - datetime.timedelta(days=7)
        two_weeks_ago_dt = dt - datetime.timedelta(days=14)

        today_blocks = self.get_blocks_for_date(dt.isoformat())
        last_week_blocks = self.get_blocks_for_date(last_week_dt.isoformat())
        two_weeks_blocks = self.get_blocks_for_date(two_weeks_ago_dt.isoformat())

        return {
            "target_date": dt.isoformat(),
            "target_weekday": dt.strftime("%A"),
            "last_week_date": last_week_dt.isoformat(),
            "two_weeks_ago_date": two_weeks_ago_dt.isoformat(),
            "today_blocks": today_blocks,
            "last_week_blocks": last_week_blocks,
            "two_weeks_blocks": two_weeks_blocks
        }

    def get_top_tags(self, limit: int = 10, days: int = 30, reference_date: Optional[str] = None) -> List[dict]:
        """
        Recommend frequent tags within a recent window (default Today-30 days).
        Falls back to all-time dataset if recent period has sparse data.
        """
        df = self.df
        if reference_date:
            try:
                ref_dt = datetime.date.fromisoformat(reference_date)
            except Exception:
                ref_dt = datetime.date.today()
        else:
            ref_dt = datetime.date.today()

        cutoff_date = (ref_dt - datetime.timedelta(days=days)).isoformat()
        recent_df = df[df["date"] >= cutoff_date] if not df.empty else df
        
        target_series = recent_df["all_tags_array"].dropna().astype(str) if not recent_df.empty else pd.Series(dtype=str)
        tag_list = []
        for s in target_series:
            if s:
                tag_list.extend(s.split(";"))
        
        # If recent period has very few tags, blend or fallback to all-time
        if len(set(tag_list)) < 3 and not df.empty:
            all_tags_series = df["all_tags_array"].dropna().astype(str)
            for s in all_tags_series:
                if s:
                    tag_list.extend(s.split(";"))

        tag_counts = collections.Counter(tag_list)
        
        results = []
        for tag, count in tag_counts.most_common(limit):
            code = TAG_TO_CATEGORY.get(tag, -1)
            cat_info = CATEGORY_INFO.get(code, CATEGORY_INFO[-1])
            results.append({
                "tag": tag,
                "count": count,
                "category_code": code,
                "category_name": cat_info["name"],
                "color": cat_info["color"]
            })
        return results

    def reclassify_tag(self, tag: str, category_code: int, reclassify_historical: bool = True) -> int:
        """
        Add or reassign a tag to a new category, persisting to tags_custom.json.
        Optionally re-evaluates and updates all historical blocks with this tag.
        """
        clean_tag = tag.lstrip("#").strip().lower()
        if not clean_tag:
            return 0
        
        # 1. Update in-memory mapping
        TAG_TO_CATEGORY[clean_tag] = category_code
        
        # 2. Persist to tags_custom.json
        custom_tags = load_custom_tags()
        custom_tags[clean_tag] = category_code
        save_custom_tags(custom_tags)
        
        # 3. Reclassify historical rows if requested
        updated_count = 0
        if reclassify_historical and not self.df.empty:
            pattern = r'(?:^|;)' + re.escape(clean_tag) + r'(?:;|$)'
            mask = self.df["all_tags_array"].astype(str).str.contains(pattern, na=False)
            indices_to_update = self.df[mask].index
            for idx in indices_to_update:
                entry_text = str(self.df.at[idx, "entry"])
                new_code, new_tags = parse_entry(entry_text)
                self.df.at[idx, "primary_category_code"] = new_code
                self.df.at[idx, "all_tags_array"] = new_tags
                updated_count += 1
            
            if updated_count > 0:
                temp_path = self.csv_path + ".tmp"
                self.df.to_csv(temp_path, index=False, quoting=csv.QUOTE_MINIMAL)
                os.replace(temp_path, self.csv_path)
                
        return updated_count

    def remove_custom_tag(self, tag: str, reclassify_historical: bool = True) -> int:
        """Remove custom override for a tag, restoring canonical taxonomy or unmapped."""
        clean_tag = tag.lstrip("#").strip().lower()
        custom_tags = load_custom_tags()
        if clean_tag in custom_tags:
            del custom_tags[clean_tag]
            save_custom_tags(custom_tags)
        
        if clean_tag in CANONICAL_TAG_TO_CATEGORY:
            TAG_TO_CATEGORY[clean_tag] = CANONICAL_TAG_TO_CATEGORY[clean_tag]
        elif clean_tag in TAG_TO_CATEGORY:
            del TAG_TO_CATEGORY[clean_tag]
            
        updated_count = 0
        if reclassify_historical and not self.df.empty:
            pattern = r'(?:^|;)' + re.escape(clean_tag) + r'(?:;|$)'
            mask = self.df["all_tags_array"].astype(str).str.contains(pattern, na=False)
            indices_to_update = self.df[mask].index
            for idx in indices_to_update:
                entry_text = str(self.df.at[idx, "entry"])
                new_code, new_tags = parse_entry(entry_text)
                self.df.at[idx, "primary_category_code"] = new_code
                self.df.at[idx, "all_tags_array"] = new_tags
                updated_count += 1
            
            if updated_count > 0:
                temp_path = self.csv_path + ".tmp"
                self.df.to_csv(temp_path, index=False, quoting=csv.QUOTE_MINIMAL)
                os.replace(temp_path, self.csv_path)
                
        return updated_count

    def batch_reclassify_tags(self, tags: List[str], category_code: int, reclassify_historical: bool = True) -> int:
        """Batch assign multiple tags to a category in one transaction."""
        custom_tags = load_custom_tags()
        clean_tags = []
        for t in tags:
            clean = t.lstrip("#").strip().lower()
            if clean:
                TAG_TO_CATEGORY[clean] = category_code
                custom_tags[clean] = category_code
                clean_tags.append(clean)
        
        save_custom_tags(custom_tags)

        updated_count = 0
        if reclassify_historical and clean_tags and not self.df.empty:
            regex_union = "|".join([re.escape(t) for t in clean_tags])
            pattern = r'(?:^|;)(?:' + regex_union + r')(?:;|$)'
            mask = self.df["all_tags_array"].astype(str).str.contains(pattern, na=False)
            indices_to_update = self.df[mask].index
            for idx in indices_to_update:
                entry_text = str(self.df.at[idx, "entry"])
                new_code, new_tags = parse_entry(entry_text)
                self.df.at[idx, "primary_category_code"] = new_code
                self.df.at[idx, "all_tags_array"] = new_tags
                updated_count += 1
            
            if updated_count > 0:
                temp_path = self.csv_path + ".tmp"
                self.df.to_csv(temp_path, index=False, quoting=csv.QUOTE_MINIMAL)
                os.replace(temp_path, self.csv_path)

        return updated_count

    def find_and_replace(
        self,
        find_text: str,
        replace_text: str,
        whole_word_only: bool = True,
        case_sensitive: bool = False,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        dry_run: bool = True
    ) -> dict:
        """
        Find and replace text or tags across historical blocks.
        When dry_run=True, previews changes without writing.
        """
        raw_find = (find_text or "").strip()
        raw_replace = (replace_text or "").strip()
        if not raw_find:
            return {"count": 0, "affected_rows": [], "dry_run": dry_run}

        escaped_find = re.escape(raw_find)
        if whole_word_only:
            if raw_find.startswith("#"):
                pattern_str = escaped_find + r'(?![a-zA-Z0-9_&])'
            else:
                pattern_str = r'\b' + escaped_find + r'\b'
        else:
            pattern_str = escaped_find

        flags = 0 if case_sensitive else re.IGNORECASE
        try:
            regex = re.compile(pattern_str, flags)
        except Exception as e:
            return {"error": f"Invalid search pattern: {e}", "count": 0, "affected_rows": []}

        affected_rows = []
        indices_to_update = []
        new_entries = {}

        df_subset = self.df
        if start_date:
            df_subset = df_subset[df_subset["date"] >= start_date]
        if end_date:
            df_subset = df_subset[df_subset["date"] <= end_date]

        for idx, row in df_subset.iterrows():
            entry_text = str(row["entry"]) if pd.notna(row["entry"]) else ""
            if not entry_text:
                continue

            if regex.search(entry_text):
                updated_entry = regex.sub(raw_replace, entry_text)
                if updated_entry != entry_text:
                    indices_to_update.append(idx)
                    new_entries[idx] = updated_entry
                    affected_rows.append({
                        "date": str(row["date"]),
                        "block_index": int(row["block_index"]),
                        "time_label": str(row["time_label"]),
                        "old_entry": entry_text,
                        "new_entry": updated_entry
                    })

        # If not dry run, apply to dataframe and persist atomically
        if not dry_run and indices_to_update:
            for idx in indices_to_update:
                upd = new_entries[idx]
                code, tags_str = parse_entry(upd)
                self.df.at[idx, "entry"] = upd
                self.df.at[idx, "primary_category_code"] = code
                self.df.at[idx, "all_tags_array"] = tags_str

            temp_path = self.csv_path + ".tmp"
            self.df.to_csv(temp_path, index=False, quoting=csv.QUOTE_MINIMAL)
            os.replace(temp_path, self.csv_path)

        return {
            "find_text": raw_find,
            "replace_text": raw_replace,
            "dry_run": dry_run,
            "count": len(affected_rows),
            "affected_rows": affected_rows[:100],  # Return up to 100 preview diffs
            "total_matches": len(affected_rows)
        }

    def get_tag_directory(self) -> dict:
        """
        Group all tags by category/folder (0..9 and unmatched -1).
        Includes canonical taxonomy tags and all historical tags with usage counts.
        """
        all_tags_series = self.df["all_tags_array"].dropna().astype(str)
        tag_counts = collections.Counter()
        for s in all_tags_series:
            if s:
                for t in s.split(";"):
                    if t:
                        tag_counts[t.lower()] += 1

        all_known_tags = set(TAG_TO_CATEGORY.keys()) | set(tag_counts.keys())
        tags_by_cat = collections.defaultdict(set)
        for t in all_known_tags:
            cat = TAG_TO_CATEGORY.get(t, -1)
            tags_by_cat[cat].add(t)

        folder_list = []
        target_codes = list(range(10)) + [-1]
        total_unique_tags = 0
        total_tag_instances = sum(tag_counts.values())

        custom_tag_map = load_custom_tags()
        for code in target_codes:
            info = CATEGORY_INFO.get(code, CATEGORY_INFO[-1])
            tag_set = tags_by_cat.get(code, set())
            total_unique_tags += len(tag_set)

            # Sort tags: most used first, then alphabetically
            sorted_tags = sorted(
                tag_set,
                key=lambda t: (-tag_counts.get(t, 0), t)
            )

            tag_items = []
            folder_usage_count = 0
            for t in sorted_tags:
                cnt = tag_counts.get(t, 0)
                folder_usage_count += cnt
                tag_items.append({
                    "tag": t,
                    "count": cnt,
                    "is_canonical": (t in CANONICAL_TAG_TO_CATEGORY),
                    "is_custom": (t in custom_tag_map)
                })

            folder_list.append({
                "category_code": code,
                "name": info["name"],
                "color": info["color"],
                "description": info["description"],
                "tag_count": len(tag_items),
                "total_usage": folder_usage_count,
                "tags": tag_items
            })

        return {
            "total_folders": len(folder_list),
            "total_unique_tags": total_unique_tags,
            "total_tag_instances": total_tag_instances,
            "folders": folder_list
        }

    def get_suggestions(self, date_str: Optional[str] = None, block_index: Optional[int] = None, q: Optional[str] = None) -> dict:
        raw_q = (q or "").strip()
        is_explicit_tag_query = raw_q.startswith("#")
        clean_q = raw_q[1:].lower() if is_explicit_tag_query else raw_q.lower()

        # 1. Matching tags with prefix priority (e.g. #w matches #walk, #writing before #news)
        all_tags_series = self.df["all_tags_array"].dropna().astype(str)
        tag_list = []
        for s in all_tags_series:
            if s:
                tag_list.extend(s.split(";"))
        tag_counts = collections.Counter(tag_list)

        prefix_matches = []
        other_matches = []
        for tag, count in tag_counts.most_common():
            cat_code = TAG_TO_CATEGORY.get(tag, -1)
            cat_info = CATEGORY_INFO.get(cat_code, CATEGORY_INFO[-1])
            item = {
                "tag": tag,
                "count": count,
                "category_code": cat_code,
                "category_name": cat_info["name"],
                "color": cat_info["color"]
            }
            if not clean_q:
                prefix_matches.append(item)
            elif tag.startswith(clean_q):
                prefix_matches.append(item)
            elif clean_q in tag:
                other_matches.append(item)
            if len(prefix_matches) + len(other_matches) >= 30:
                break

        matching_tags = (prefix_matches + other_matches)[:25]

        # 2. Context-aware historical suggestion for this exact time block (e.g. last Monday at 10:00 AM)
        # Note: If user is typing an explicit hashtag (e.g. #w), do NOT show sentence recurrence routines
        recurrence_suggestions = []
        last_week_entry = None

        if not is_explicit_tag_query and date_str and block_index is not None and 0 <= block_index < 48:
            try:
                curr_dt = datetime.date.fromisoformat(date_str)
                # Last week at this time:
                lw_dt = curr_dt - datetime.timedelta(days=7)
                lw_match = self.df[(self.df["date"] == lw_dt.isoformat()) & (self.df["block_index"] == block_index)]
                if not lw_match.empty and str(lw_match.iloc[0]["entry"]).strip():
                    lw_entry = str(lw_match.iloc[0]["entry"]).strip()
                    # Only suggest if query is empty OR if the entry matches what user typed
                    if not clean_q or clean_q in lw_entry.lower() or lw_entry.lower().startswith(clean_q):
                        code, tags = parse_entry(lw_entry)
                        cat_info = CATEGORY_INFO.get(code, CATEGORY_INFO[-1])
                        last_week_entry = {
                            "date": lw_dt.isoformat(),
                            "time_label": STANDARD_TIME_LABELS[block_index],
                            "entry": lw_entry,
                            "category_code": code,
                            "category_name": cat_info["name"],
                            "color": cat_info["color"],
                            "label": f"Same time last {lw_dt.strftime('%a')}"
                        }

                # Historical frequent entries on the same weekday at this block_index:
                weekday_num = curr_dt.weekday()
                all_dates = self.df["date"].unique()
                matching_weekday_dates = [
                    d for d in all_dates if (datetime.date.fromisoformat(d).weekday() == weekday_num and d < date_str)
                ]
                if matching_weekday_dates:
                    weekday_df = self.df[(self.df["date"].isin(matching_weekday_dates)) & (self.df["block_index"] == block_index)]
                    valid_entries = weekday_df[weekday_df["entry"].str.strip() != ""]["entry"].tolist()
                    entry_counts = collections.Counter(valid_entries)
                    for ent, cnt in entry_counts.most_common(5):
                        if last_week_entry and ent == last_week_entry["entry"]:
                            continue
                        if clean_q and clean_q not in ent.lower() and not ent.lower().startswith(clean_q):
                            continue
                        code, tags = parse_entry(ent)
                        cat_info = CATEGORY_INFO.get(code, CATEGORY_INFO[-1])
                        recurrence_suggestions.append({
                            "entry": ent,
                            "count": cnt,
                            "category_code": code,
                            "category_name": cat_info["name"],
                            "color": cat_info["color"],
                            "label": f"Frequent on {curr_dt.strftime('%a')}s ({cnt}x)"
                        })
            except Exception:
                pass

        return {
            "query": clean_q,
            "matching_tags": matching_tags,
            "last_week_entry": last_week_entry,
            "recurrence_suggestions": recurrence_suggestions
        }

    def get_stats(
        self,
        date_str: str,
        range_type: str = "week",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        try:
            dt = datetime.date.fromisoformat(date_str)
        except Exception:
            dt = datetime.date.today()

        if start_date and end_date:
            try:
                s_dt = datetime.date.fromisoformat(start_date)
                e_dt = datetime.date.fromisoformat(end_date)
                if s_dt > e_dt:
                    s_dt, e_dt = e_dt, s_dt
                sub_df = self.df[(self.df["date"] >= s_dt.isoformat()) & (self.df["date"] <= e_dt.isoformat())]
                if s_dt == e_dt:
                    title = f"Day · {s_dt.strftime('%b %d, %Y (%A)')}"
                else:
                    title = f"{s_dt.strftime('%b %d, %Y')} – {e_dt.strftime('%b %d, %Y')}"
            except Exception:
                sub_df = self.df[self.df["date"] == dt.isoformat()]
                title = f"Day · {dt.strftime('%b %d, %Y (%A)')}"
        elif range_type == "day":
            sub_df = self.df[self.df["date"] == dt.isoformat()]
            title = f"Day · {dt.strftime('%b %d, %Y (%A)')}"
        elif range_type == "4w":
            start_dt = dt - datetime.timedelta(days=27)
            sub_df = self.df[(self.df["date"] >= start_dt.isoformat()) & (self.df["date"] <= dt.isoformat())]
            title = f"4 Weeks · {start_dt.strftime('%b %d')} – {dt.strftime('%b %d, %Y')}"
        elif range_type == "12w":
            start_dt = dt - datetime.timedelta(days=83)
            sub_df = self.df[(self.df["date"] >= start_dt.isoformat()) & (self.df["date"] <= dt.isoformat())]
            title = f"12 Weeks · {start_dt.strftime('%b %d')} – {dt.strftime('%b %d, %Y')}"
        elif range_type == "month":
            start_dt = dt - datetime.timedelta(days=29)
            sub_df = self.df[(self.df["date"] >= start_dt.isoformat()) & (self.df["date"] <= dt.isoformat())]
            title = f"30 Days · {start_dt.strftime('%b %d')} – {dt.strftime('%b %d, %Y')}"
        else:  # week (7 days ending on dt)
            start_dt = dt - datetime.timedelta(days=6)
            sub_df = self.df[(self.df["date"] >= start_dt.isoformat()) & (self.df["date"] <= dt.isoformat())]
            title = f"7 Days · {start_dt.strftime('%b %d')} – {dt.strftime('%b %d, %Y')}"

        total_tracked_blocks = len(sub_df[sub_df["entry"].str.strip() != ""])
        total_tracked_hours = total_tracked_blocks * 0.5
        total_period_hours = len(sub_df) * 0.5

        cat_counts = sub_df[sub_df["entry"].str.strip() != ""]["primary_category_code"].value_counts().to_dict()
        category_breakdown = []
        for code, info in sorted(CATEGORY_INFO.items(), key=lambda x: x[0]):
            count = cat_counts.get(code, 0)
            hours = count * 0.5
            pct = (hours / max(0.1, total_tracked_hours)) * 100 if total_tracked_hours > 0 else 0
            category_breakdown.append({
                "code": code,
                "name": info["name"],
                "color": info["color"],
                "hours": round(hours, 1),
                "blocks": count,
                "percentage": round(pct, 1)
            })

        tag_list = []
        for tags_str in sub_df["all_tags_array"].dropna():
            if tags_str:
                tag_list.extend(tags_str.split(";"))
        tag_counts = collections.Counter(tag_list)
        top_tags = []
        for t, cnt in tag_counts.most_common(12):
            cat_code = TAG_TO_CATEGORY.get(t, -1)
            top_tags.append({
                "tag": t,
                "count": cnt,
                "hours": round(cnt * 0.5, 1),
                "color": CATEGORY_INFO.get(cat_code, CATEGORY_INFO[-1])["color"]
            })

        return {
            "range": range_type,
            "title": title,
            "total_tracked_hours": round(total_tracked_hours, 1),
            "total_period_hours": round(total_period_hours, 1),
            "tracking_percentage": round((total_tracked_hours / max(0.1, total_period_hours)) * 100, 1) if total_period_hours > 0 else 0,
            "category_breakdown": category_breakdown,
            "top_tags": top_tags
        }

    def get_course_pacing(self, date_str: str) -> dict:
        try:
            dt = datetime.date.fromisoformat(date_str)
        except Exception:
            dt = datetime.date.today()
        
        # Determine current week bounds: Monday to Sunday
        monday = dt - datetime.timedelta(days=dt.weekday())
        sunday = monday + datetime.timedelta(days=6)
        m_str = monday.isoformat()
        s_str = sunday.isoformat()

        # Day progress through the week (Monday=1/7, Sunday=7/7)
        day_progress = (dt.weekday() + 1) / 7.0
        
        week_df = self.df[(self.df["date"] >= m_str) & (self.df["date"] <= s_str)]
        targets = load_course_targets()

        results = []
        total_target_hours = 0.0
        total_actual_hours = 0.0

        for tag_raw, target_val in targets.items():
            clean_tag = tag_raw.lstrip("#").lower()
            target_h = float(target_val)
            total_target_hours += target_h

            if not week_df.empty:
                pattern = r'(?i)(?:^|;|\s|#)' + re.escape(clean_tag) + r'(?:$|;|\s)'
                mask = (
                    week_df["all_tags_array"].fillna("").str.contains(pattern, regex=True) |
                    week_df["entry"].fillna("").str.contains(r'(?i)#' + re.escape(clean_tag) + r'\b', regex=True)
                )
                actual_blocks = len(week_df[mask])
            else:
                actual_blocks = 0

            actual_h = actual_blocks * 0.5
            total_actual_hours += actual_h
            pct = round((actual_h / target_h) * 100, 1) if target_h > 0 else 0.0

            expected_h = round(target_h * day_progress, 1)
            if actual_h >= target_h:
                status = "Target Met"
                status_badge = "success"
            elif actual_h >= expected_h:
                status = "On Track"
                status_badge = "info"
            else:
                status = "Lagging"
                status_badge = "warning"

            results.append({
                "tag": f"#{clean_tag}",
                "clean_tag": clean_tag,
                "target_hours": target_h,
                "actual_hours": actual_h,
                "percentage": pct,
                "expected_hours": expected_h,
                "status": status,
                "status_badge": status_badge
            })

        overall_pct = round((total_actual_hours / total_target_hours) * 100, 1) if total_target_hours > 0 else 0.0
        return {
            "reference_date": date_str,
            "week_start": m_str,
            "week_end": s_str,
            "week_label": f"{monday.strftime('%b %d')} - {sunday.strftime('%b %d, %Y')}",
            "day_of_week": dt.strftime("%A"),
            "day_progress_pct": round(day_progress * 100, 1),
            "courses": results,
            "total_target_hours": total_target_hours,
            "total_actual_hours": total_actual_hours,
            "overall_percentage": overall_pct
        }

    def get_chronobiology(self, days: int = 30, reference_date: Optional[str] = None) -> dict:
        try:
            if reference_date:
                ref_dt = datetime.date.fromisoformat(reference_date)
            else:
                ref_dt = datetime.date.today()
        except Exception:
            ref_dt = datetime.date.today()

        if days > 0:
            start_dt = ref_dt - datetime.timedelta(days=days - 1)
            start_str = start_dt.isoformat()
            end_str = ref_dt.isoformat()
            scoped_df = self.df[(self.df["date"] >= start_str) & (self.df["date"] <= end_str)]
        else:
            scoped_df = self.df
            if not scoped_df.empty:
                start_str = scoped_df["date"].min()
                end_str = scoped_df["date"].max()
            else:
                start_str = ref_dt.isoformat()
                end_str = ref_dt.isoformat()

        if scoped_df.empty:
            return {
                "days_analyzed": 0,
                "start_date": start_str,
                "end_date": end_str,
                "avg_sleep_hours": 0.0,
                "last_7_days_avg_sleep": 0.0,
                "sleep_debt_hours": 0.0,
                "weekday_sleep_midpoint": "--:--",
                "weekend_sleep_midpoint": "--:--",
                "social_jetlag_minutes": 0,
                "social_jetlag_hours": 0.0,
                "chronotype": "Insufficient Data",
                "peak_focus_window": "N/A",
                "diurnal_profile": []
            }

        daily_sleep = []
        weekday_midpoints_rad = []
        weekend_midpoints_rad = []

        grouped = scoped_df.groupby("date")
        total_days_evaluated = len(grouped)

        for d_str, day_group in grouped:
            try:
                cur_dt = datetime.date.fromisoformat(d_str)
                is_weekend = (cur_dt.weekday() >= 5)
            except Exception:
                is_weekend = False

            sleep_rows = day_group[day_group["primary_category_code"] == 0]
            sleep_blocks = len(sleep_rows)
            sleep_hours = sleep_blocks * 0.5

            if sleep_blocks > 0:
                angles = [2.0 * math.pi * (row["block_index"] + 0.5) / 48.0 for _, row in sleep_rows.iterrows()]
                mean_cos = sum(math.cos(a) for a in angles) / len(angles)
                mean_sin = sum(math.sin(a) for a in angles) / len(angles)
                theta_mean = math.atan2(mean_sin, mean_cos) % (2.0 * math.pi)
                midpoint_h = (theta_mean / (2.0 * math.pi)) * 24.0

                h_int = int(midpoint_h)
                m_int = int((midpoint_h - h_int) * 60)
                midpoint_str = f"{h_int:02d}:{m_int:02d}"

                if is_weekend:
                    weekend_midpoints_rad.append(theta_mean)
                else:
                    weekday_midpoints_rad.append(theta_mean)

                daily_sleep.append({
                    "date": d_str,
                    "sleep_hours": sleep_hours,
                    "midpoint_hours": round(midpoint_h, 2),
                    "midpoint_str": midpoint_str,
                    "is_weekend": is_weekend
                })

        all_sleep_h = [d["sleep_hours"] for d in daily_sleep]
        avg_sleep_hours = round(sum(all_sleep_h) / len(all_sleep_h), 2) if all_sleep_h else 0.0

        def circular_mean_hours(rad_list: List[float]) -> Tuple[float, str]:
            if not rad_list:
                return 0.0, "--:--"
            m_cos = sum(math.cos(r) for r in rad_list) / len(rad_list)
            m_sin = sum(math.sin(r) for r in rad_list) / len(rad_list)
            theta = math.atan2(m_sin, m_cos) % (2.0 * math.pi)
            hours = (theta / (2.0 * math.pi)) * 24.0
            h = int(hours)
            m = int((hours - h) * 60)
            return round(hours, 2), f"{h:02d}:{m:02d}"

        weekday_mp_h, weekday_mp_str = circular_mean_hours(weekday_midpoints_rad)
        weekend_mp_h, weekend_mp_str = circular_mean_hours(weekend_midpoints_rad)

        if weekday_midpoints_rad and weekend_midpoints_rad:
            diff_h = abs(weekend_mp_h - weekday_mp_h)
            if diff_h > 12.0:
                diff_h = 24.0 - diff_h
            social_jetlag_minutes = int(round(diff_h * 60))
        else:
            social_jetlag_minutes = 0

        diurnal_profile = []
        morning_focus_count = 0
        evening_focus_count = 0

        for b_idx in range(48):
            b_df = scoped_df[scoped_df["block_index"] == b_idx]
            n_samples = max(1, total_days_evaluated)
            study_cnt = len(b_df[b_df["primary_category_code"] == 1])
            proj_cnt = len(b_df[b_df["primary_category_code"] == 3])
            sleep_cnt = len(b_df[b_df["primary_category_code"] == 0])
            deep_work_cnt = study_cnt + proj_cnt

            if 12 <= b_idx <= 27:
                morning_focus_count += deep_work_cnt
            elif b_idx >= 36 or b_idx <= 3:
                evening_focus_count += deep_work_cnt

            diurnal_profile.append({
                "block_index": b_idx,
                "time_label": STANDARD_TIME_LABELS[b_idx],
                "deep_work_probability": round(deep_work_cnt / n_samples, 3),
                "sleep_probability": round(sleep_cnt / n_samples, 3),
                "deep_work_count": deep_work_cnt,
                "sleep_count": sleep_cnt
            })

        best_window_score = -1
        best_window_start = 0
        for i in range(46):
            w_score = sum(diurnal_profile[i + k]["deep_work_count"] for k in range(3))
            if w_score > best_window_score:
                best_window_score = w_score
                best_window_start = i

        peak_window_label = f"{STANDARD_TIME_LABELS[best_window_start].split(' - ')[0]} - {STANDARD_TIME_LABELS[best_window_start + 2].split(' - ')[1]}"

        if evening_focus_count > morning_focus_count * 1.3:
            chronotype = "Night Owl (Vesperal: Strong evening focus)"
        elif morning_focus_count > evening_focus_count * 1.3:
            chronotype = "Early Bird (Matutinal: Morning focus peak)"
        else:
            chronotype = "Bimodal / Balanced Focus"

        last7_sleep = [d["sleep_hours"] for d in daily_sleep[-7:]] if daily_sleep else []
        last7_avg = round(sum(last7_sleep) / len(last7_sleep), 2) if last7_sleep else avg_sleep_hours
        sleep_debt_h = round((8.0 - last7_avg) * len(last7_sleep), 1)

        return {
            "days_analyzed": total_days_evaluated,
            "start_date": start_str,
            "end_date": end_str,
            "avg_sleep_hours": avg_sleep_hours,
            "last_7_days_avg_sleep": last7_avg,
            "sleep_debt_hours": sleep_debt_h,
            "weekday_sleep_midpoint": weekday_mp_str,
            "weekend_sleep_midpoint": weekend_mp_str,
            "social_jetlag_minutes": social_jetlag_minutes,
            "social_jetlag_hours": round(social_jetlag_minutes / 60.0, 2),
            "chronotype": chronotype,
            "peak_focus_window": peak_window_label,
            "diurnal_profile": diurnal_profile
        }

    def get_extended_stats(
        self,
        days: int = 30,
        reference_date: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        try:
            if reference_date:
                ref_dt = datetime.date.fromisoformat(reference_date)
            else:
                ref_dt = datetime.date.today()
        except Exception:
            ref_dt = datetime.date.today()

        if start_date and end_date:
            try:
                s_dt = datetime.date.fromisoformat(start_date)
                e_dt = datetime.date.fromisoformat(end_date)
                if s_dt > e_dt:
                    s_dt, e_dt = e_dt, s_dt
                start_str = s_dt.isoformat()
                end_str = e_dt.isoformat()
                scoped_df = self.df[(self.df["date"] >= start_str) & (self.df["date"] <= end_str)]
            except Exception:
                start_str = ref_dt.isoformat()
                end_str = ref_dt.isoformat()
                scoped_df = self.df[self.df["date"] == start_str]
        elif days > 0:
            start_dt = ref_dt - datetime.timedelta(days=days - 1)
            start_str = start_dt.isoformat()
            end_str = ref_dt.isoformat()
            scoped_df = self.df[(self.df["date"] >= start_str) & (self.df["date"] <= end_str)]
        else:
            scoped_df = self.df
            if not scoped_df.empty:
                start_str = scoped_df["date"].min()
                end_str = scoped_df["date"].max()
            else:
                start_str = ref_dt.isoformat()
                end_str = ref_dt.isoformat()

        total_days_evaluated = max(1, len(scoped_df["date"].unique())) if not scoped_df.empty else 1

        # 1. Deep vs Shallow Work
        deep_df = scoped_df[scoped_df["primary_category_code"].isin([1, 2, 3])]
        shallow_df = scoped_df[scoped_df["primary_category_code"].isin([5, 6, 7, 9])]
        sleep_df = scoped_df[scoped_df["primary_category_code"] == 0]
        exercise_df = scoped_df[scoped_df["primary_category_code"] == 4]

        deep_work_hours = round(len(deep_df) * 0.5, 1)
        shallow_work_hours = round(len(shallow_df) * 0.5, 1)
        sleep_hours = round(len(sleep_df) * 0.5, 1)
        exercise_hours = round(len(exercise_df) * 0.5, 1)

        deep_shallow_ratio = round(deep_work_hours / max(0.5, shallow_work_hours), 2)
        daily_avg_deep_work = round(deep_work_hours / total_days_evaluated, 2)
        awake_hours = max(1.0, (total_days_evaluated * 24.0) - sleep_hours)
        focus_density_pct = round((deep_work_hours / awake_hours) * 100.0, 1)

        # 2. Sleep Regularity Index (SRI)
        sri_score = 0.0
        sri_status = "Insufficient Data"
        if not scoped_df.empty:
            scoped_sleep = scoped_df.copy()
            scoped_sleep["is_sleep"] = (scoped_sleep["primary_category_code"] == 0)
            pivot_sleep = scoped_sleep.pivot(index="date", columns="block_index", values="is_sleep").sort_index()
            dates_list = list(pivot_sleep.index)
            matches = 0
            total_compared = 0
            for i in range(len(dates_list) - 1):
                try:
                    d1 = datetime.date.fromisoformat(dates_list[i])
                    d2 = datetime.date.fromisoformat(dates_list[i + 1])
                    if (d2 - d1).days == 1:
                        row1 = pivot_sleep.loc[dates_list[i]]
                        row2 = pivot_sleep.loc[dates_list[i + 1]]
                        valid = row1.notna() & row2.notna()
                        matches += int((row1[valid] == row2[valid]).sum())
                        total_compared += int(valid.sum())
                except Exception:
                    pass
            if total_compared > 0:
                prop = matches / total_compared
                sri_raw = -100.0 + (200.0 * prop)
                sri_score = round(max(0.0, min(100.0, sri_raw)), 1)
                if sri_score >= 80.0:
                    sri_status = "High Regularity (Consistent Circadian Sync)"
                elif sri_score >= 65.0:
                    sri_status = "Moderate Regularity (Typical Student Rhythm)"
                else:
                    sri_status = "Variable Sleep Rhythm (Social Jetlag Risk)"

        # 3. Day-of-Week Focus Rhythm (Scoped to selected range)
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        day_rhythm = []
        peak_day = "Wednesday"
        peak_day_hours = 0.0
        lowest_day = "Saturday"
        lowest_day_hours = 999.0

        if not scoped_df.empty:
            rhythm_df = scoped_df.copy()
            rhythm_df["dt"] = pd.to_datetime(rhythm_df["date"], errors="coerce")
            rhythm_df = rhythm_df.dropna(subset=["dt"])
            rhythm_df["weekday_name"] = rhythm_df["dt"].dt.day_name()
            rhythm_df["is_deep"] = rhythm_df["primary_category_code"].isin([1, 2, 3])

            for d_name in day_names:
                sub = rhythm_df[rhythm_df["weekday_name"] == d_name]
                n_uniq = len(sub["date"].unique())
                d_deep_blocks = len(sub[sub["is_deep"]])
                avg_h = round((d_deep_blocks * 0.5) / n_uniq, 2) if n_uniq > 0 else 0.0
                day_rhythm.append({
                    "day": d_name[:3],
                    "day_full": d_name,
                    "avg_focus_hours": avg_h,
                    "sample_days": n_uniq
                })
                if n_uniq > 0 and avg_h >= peak_day_hours:
                    peak_day_hours = avg_h
                    peak_day = d_name
                if n_uniq > 0 and avg_h < lowest_day_hours:
                    lowest_day_hours = avg_h
                    lowest_day = d_name

        # 3b. 24-Hour Diurnal Focus & Peak Productive Hour (Scoped to selected range)
        diurnal_focus = []
        hour_totals = {h: 0.0 for h in range(24)}
        for b in range(48):
            b_sub = scoped_df[scoped_df["block_index"] == b] if not scoped_df.empty else scoped_df
            dw_cnt = int((b_sub["primary_category_code"].isin([1, 2, 3])).sum()) if not b_sub.empty else 0
            sl_cnt = int((b_sub["primary_category_code"] == 0).sum()) if not b_sub.empty else 0
            diurnal_focus.append({
                "block_index": b,
                "deep_work_hours": round(dw_cnt * 0.5, 1),
                "sleep_hours": round(sl_cnt * 0.5, 1),
            })
            hour_totals[b // 2] += dw_cnt * 0.5

        best_hour = max(hour_totals.items(), key=lambda kv: kv[1])
        peak_productive_hour = f"{best_hour[0]:02d}:00 - {(best_hour[0] + 1) % 24:02d}:00" if best_hour[1] > 0 else "—"
        peak_productive_hour_hours = round(best_hour[1], 1)
        
        max_rhythm_h = max(1.0, max([d["avg_focus_hours"] for d in day_rhythm] or [1.0]))
        for d in day_rhythm:
            d["pct_of_peak"] = round((d["avg_focus_hours"] / max_rhythm_h) * 100.0, 1)

        # 4. Diurnal Quadrants
        total_deep_blocks = max(1, len(deep_df))
        quadrants = [
            {"label": "Late Night / Dawn", "time": "00:00 - 06:00", "blocks": (0, 11), "color": "var(--accent-purple)"},
            {"label": "Morning", "time": "06:00 - 12:00", "blocks": (12, 23), "color": "var(--accent-blue)"},
            {"label": "Afternoon", "time": "12:00 - 18:00", "blocks": (24, 35), "color": "var(--accent-orange)"},
            {"label": "Evening / Night", "time": "18:00 - 24:00", "blocks": (36, 47), "color": "var(--accent-green)"}
        ]
        quadrant_data = []
        for q in quadrants:
            b_start, b_end = q["blocks"]
            q_cnt = len(deep_df[deep_df["block_index"].between(b_start, b_end)])
            q_hours = round(q_cnt * 0.5, 1)
            q_pct = round((q_cnt / total_deep_blocks) * 100.0, 1)
            quadrant_data.append({
                "label": q["label"],
                "time": q["time"],
                "hours": q_hours,
                "percentage": q_pct,
                "color": q["color"]
            })

        # 5. Continuous Focus Streaks & Session Endurance
        ref_day_df = self.df[self.df["date"] == ref_dt.isoformat()].sort_values("block_index")
        cur_streak = 0
        max_streak = 0
        for _, row in ref_day_df.iterrows():
            if row["primary_category_code"] in [1, 2, 3]:
                cur_streak += 1
                if cur_streak > max_streak:
                    max_streak = cur_streak
            else:
                cur_streak = 0
        max_stretch_today = round(max_streak * 0.5, 1)

        all_bouts = []
        for _, grp in scoped_df.groupby("date"):
            sorted_grp = grp.sort_values("block_index")
            b_cnt = 0
            for _, r in sorted_grp.iterrows():
                if r["primary_category_code"] in [1, 2, 3]:
                    b_cnt += 1
                else:
                    if b_cnt > 0:
                        all_bouts.append(b_cnt)
                    b_cnt = 0
            if b_cnt > 0:
                all_bouts.append(b_cnt)
        avg_bout_hours = round((sum(all_bouts) / len(all_bouts) * 0.5), 1) if all_bouts else 0.0

        # 6. Lifetime Archive & Consistency
        lifetime_dates = sorted(self.df["date"].unique())
        lifetime_days = len(lifetime_dates)
        filled_rows = len(self.df[self.df["primary_category_code"] != -2])
        lifetime_hours = round(filled_rows * 0.5, 1)
        lifetime_fill_rate = round((filled_rows / max(1, lifetime_days * 48)) * 100.0, 1)

        active_streak = 0
        check_dt = ref_dt
        while True:
            c_str = check_dt.isoformat()
            day_rows = self.df[(self.df["date"] == c_str) & (self.df["primary_category_code"] != -2)]
            if len(day_rows) >= 24:
                active_streak += 1
                check_dt -= datetime.timedelta(days=1)
            else:
                if check_dt == ref_dt and len(day_rows) < 24:
                    check_dt -= datetime.timedelta(days=1)
                    continue
                break

        return {
            "start_date": start_str,
            "end_date": end_str,
            "days_analyzed": total_days_evaluated,
            "deep_work_hours": deep_work_hours,
            "shallow_work_hours": shallow_work_hours,
            "sleep_hours": sleep_hours,
            "exercise_hours": exercise_hours,
            "deep_shallow_ratio": deep_shallow_ratio,
            "daily_avg_deep_work": daily_avg_deep_work,
            "focus_density_pct": focus_density_pct,
            "sri_score": sri_score,
            "sri_status": sri_status,
            "day_rhythm": day_rhythm,
            "peak_day": peak_day,
            "peak_day_hours": peak_day_hours,
            "lowest_day": lowest_day,
            "lowest_day_hours": lowest_day_hours,
            "peak_productive_hour": peak_productive_hour,
            "peak_productive_hour_hours": peak_productive_hour_hours,
            "diurnal_focus": diurnal_focus,
            "quadrant_data": quadrant_data,
            "max_stretch_today": max_stretch_today,
            "avg_bout_hours": avg_bout_hours,
            "lifetime_days": lifetime_days,
            "lifetime_hours": lifetime_hours,
            "lifetime_fill_rate": lifetime_fill_rate,
            "active_streak": active_streak
        }


# --- Git Auto-Save Worker (Delegated to modular plugins/git_sync/) ---
# Implementation moved to plugins/git_sync/plugin.py
# Proxy definition instantiated after plugin_manager below.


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

    @staticmethod
    def _format_date_label(date_str: str, fmt: str = "iso_day") -> str:
        try:
            dt = datetime.date.fromisoformat(str(date_str))
        except Exception:
            return str(date_str)
        if fmt == "short_md":
            return f"{dt.strftime('%m/%d')} {dt.strftime('%a')}"
        if fmt == "day_mon":
            return dt.strftime("%d %b")
        if fmt == "weekday_d":
            return f"{dt.strftime('%a')} {dt.strftime('%d')}"
        if fmt == "iso":
            return dt.isoformat()
        return f"{dt.isoformat()} {dt.strftime('%a')}"

    def schedule_render(self):
        try:
            loop = asyncio.get_running_loop()
            if self._timer_task and not self._timer_task.done():
                self._timer_task.cancel()
            self._timer_task = loop.create_task(self._debounced_wait_and_render())
        except RuntimeError:
            pass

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

    @staticmethod
    def _generate_empty_png_bytes(theme: str = "tokyo-night") -> bytes:
        theme_style = THEME_HEATMAP_STYLES.get(theme, THEME_HEATMAP_STYLES["tokyo-night"])
        bg_col = theme_style.get("bg", "#1a1b26")
        text_col = theme_style.get("subtext", "#a9b1d6")
        fig, ax = plt.subplots(figsize=(12, 3.2), facecolor=bg_col)
        ax.set_facecolor(bg_col)
        ax.axis("off")
        ax.text(
            0.5, 0.5,
            "No time blocks logged yet.\nLog your first blocks to generate your heatmap.",
            ha="center", va="center", color=text_col, fontsize=13, family="monospace"
        )
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110, facecolor=bg_col, edgecolor="none")
        plt.close(fig)
        buf.seek(0)
        return buf.getvalue()

    def _generate_png(self):
        df = self.data_engine.df.copy()
        if df.empty:
            if os.path.exists(self.output_path):
                try:
                    os.remove(self.output_path)
                except OSError:
                    pass
            return

        pivot_df = df.pivot(index="date", columns="block_index", values="primary_category_code")
        # Ensure all 48 block columns exist (-2 = Unfilled / Blank)
        for i in range(48):
            if i not in pivot_df.columns:
                pivot_df[i] = -2
        pivot_df = pivot_df[sorted(pivot_df.columns)]
        # Sort dates: oldest top, newest bottom
        pivot_df = pivot_df.sort_index()

        theme_style = THEME_HEATMAP_STYLES.get("tokyo-night", {})
        mnemosyne_palette = dict(theme_style.get("palette", DEFAULT_PALETTE))
        mnemosyne_palette[-2] = theme_style.get("unfilled", "#16161e")
        mnemosyne_palette[-1] = theme_style.get("unmatched", "#565f89")
        for code, info in CATEGORY_INFO.items():
            if code not in mnemosyne_palette:
                mnemosyne_palette[code] = info.get("color", "#9e9e9e")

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
        date_fmt = load_config().get("heatmap_date_format", "iso_day")
        y_step = max(1, total_days // 40)
        y_ticks = list(range(0, total_days, y_step))
        y_labels = [self._format_date_label(pivot_df.index[i], date_fmt) for i in y_ticks]
        ax.set_yticks([y + 0.5 for y in y_ticks])
        ax.set_yticklabels(y_labels, rotation=0, color="#a9b1d6")

        plt.tight_layout()
        pos = ax.get_position()
        self.last_metadata = {
            "range": "all",
            "dates": list(pivot_df.index),
            "bbox": {
                "left": round(float(pos.x0), 4),
                "right": round(float(pos.x1), 4),
                "top": round(float(1.0 - pos.y1), 4),
                "bottom": round(float(1.0 - pos.y0), 4)
            }
        }
        os.makedirs(os.path.dirname(self.output_path), exist_ok=True)
        temp_img_path = self.output_path + ".tmp.png"
        fig.savefig(temp_img_path, dpi=110, facecolor=fig.get_facecolor(), edgecolor="none")
        plt.close(fig)
        os.replace(temp_img_path, self.output_path)

    def generate_scoped_heatmap_bytes(
        self,
        range_type: str = "30d",
        highlight_category: Optional[int] = None,
        reference_date: Optional[str] = None,
        theme: str = "tokyo-night"
    ) -> bytes:
        df = self.data_engine.df.copy()
        if df.empty:
            return b""

        all_dates = sorted(df["date"].unique())
        if not all_dates:
            return b""

        ref_date = reference_date if (reference_date and reference_date in all_dates) else all_dates[-1]

        # Theme styling configuration
        theme_style = THEME_HEATMAP_STYLES.get(theme, THEME_HEATMAP_STYLES["tokyo-night"])
        bg_col = theme_style["bg"]
        text_col = theme_style["text"]
        subtext_col = theme_style["subtext"]
        dim_col = theme_style["dim"]
        line_col = theme_style["line"]

        # Filter dates based on range_type
        if range_type == "7d":
            ref_idx = all_dates.index(ref_date)
            start_idx = max(0, ref_idx - 6)
            selected_dates = all_dates[start_idx : ref_idx + 1]
            df = df[df["date"].isin(selected_dates)]
            line_width = 1.2
            fig_h = max(3.5, len(selected_dates) * 0.55)
        elif range_type == "14d":
            ref_idx = all_dates.index(ref_date)
            start_idx = max(0, ref_idx - 13)
            selected_dates = all_dates[start_idx : ref_idx + 1]
            df = df[df["date"].isin(selected_dates)]
            line_width = 0.8
            fig_h = max(5.0, len(selected_dates) * 0.4)
        elif range_type == "30d":
            ref_idx = all_dates.index(ref_date)
            start_idx = max(0, ref_idx - 29)
            selected_dates = all_dates[start_idx : ref_idx + 1]
            df = df[df["date"].isin(selected_dates)]
            line_width = 0.5
            fig_h = max(7.0, len(selected_dates) * 0.28)
        elif range_type == "90d":
            ref_idx = all_dates.index(ref_date)
            start_idx = max(0, ref_idx - 89)
            selected_dates = all_dates[start_idx : ref_idx + 1]
            df = df[df["date"].isin(selected_dates)]
            line_width = 0.1
            fig_h = max(10.0, len(selected_dates) * 0.18)
        else:  # "all"
            selected_dates = all_dates
            line_width = 0.0
            fig_h = max(10.0, min(80.0, len(all_dates) * 0.12))

        pivot_df = df.pivot(index="date", columns="block_index", values="primary_category_code")
        for i in range(48):
            if i not in pivot_df.columns:
                pivot_df[i] = -2
        pivot_df = pivot_df[sorted(pivot_df.columns)].sort_index()

        unfilled_col = theme_style.get("unfilled", bg_col)
        unmatched_col = theme_style.get("unmatched", "#565f89")
        raw_palette = dict(theme_style.get("palette", DEFAULT_PALETTE))
        for code, info in CATEGORY_INFO.items():
            if code not in raw_palette:
                raw_palette[code] = info.get("color", "#9e9e9e")

        # If category isolation is enabled, dim others using theme dim color
        palette_to_use = {}
        for k, v in raw_palette.items():
            if k == -2:
                palette_to_use[k] = unfilled_col  # Unfilled always remains transparent/canvas
            elif k == -1:
                palette_to_use[k] = unmatched_col
            elif highlight_category is not None:
                if k == highlight_category:
                    palette_to_use[k] = v
                else:
                    palette_to_use[k] = dim_col
            else:
                palette_to_use[k] = v

        sorted_keys = sorted(palette_to_use.keys())
        cmap = mcolors.ListedColormap([palette_to_use[k] for k in sorted_keys])
        bounds = [k - 0.5 for k in sorted_keys] + [sorted_keys[-1] + 0.5]
        norm = mcolors.BoundaryNorm(bounds, cmap.N)

        fig, ax = plt.subplots(figsize=(16, fig_h), facecolor=bg_col)
        ax.set_facecolor(bg_col)

        sns.heatmap(
            pivot_df,
            cmap=cmap,
            norm=norm,
            cbar=False,
            ax=ax,
            linewidths=line_width,
            linecolor=line_col,
            rasterized=(line_width == 0.0)
        )

        ax.tick_params(colors=text_col, labelsize=8, left=True, bottom=True)
        title_suffix = f" · {range_type.upper()}"
        if highlight_category is not None:
            cat_name = CATEGORY_INFO.get(highlight_category, {}).get("name", f"Category {highlight_category}")
            title_suffix += f" (Highlighting: {cat_name})"
        ax.set_title(f"Mnemosyne Heatmap{title_suffix}", color=text_col, fontsize=14, pad=12, weight="bold")
        ax.set_xlabel("Time Block (30-min)", color=subtext_col, fontsize=10, labelpad=8)
        ax.set_ylabel("Date", color=subtext_col, fontsize=10, labelpad=8)

        # X-axis ticks every 2 hours
        x_ticks = list(range(0, 48, 4))
        x_labels = [f"{i//2:02d}:00" for i in x_ticks]
        ax.set_xticks([x + 0.5 for x in x_ticks])
        ax.set_xticklabels(x_labels, rotation=0, color="#a9b1d6")

        # Y-axis ticks
        date_fmt = load_config().get("heatmap_date_format", "iso_day")
        num_dates = len(pivot_df)
        if num_dates <= 35:
            y_ticks = list(range(num_dates))
            y_labels = [self._format_date_label(d, date_fmt) for d in pivot_df.index]
            ax.set_yticks([y + 0.5 for y in y_ticks])
            ax.set_yticklabels(y_labels, rotation=0, color="#a9b1d6", fontsize=9)
        else:
            y_step = max(1, num_dates // 35)
            y_ticks = list(range(0, num_dates, y_step))
            y_labels = [self._format_date_label(pivot_df.index[i], date_fmt) for i in y_ticks]
            ax.set_yticks([y + 0.5 for y in y_ticks])
            ax.set_yticklabels(y_labels, rotation=0, color="#a9b1d6", fontsize=9)

        plt.tight_layout()
        pos = ax.get_position()
        self.last_metadata = {
            "range": range_type,
            "dates": list(pivot_df.index),
            "bbox": {
                "left": round(float(pos.x0), 4),
                "right": round(float(pos.x1), 4),
                "top": round(float(1.0 - pos.y1), 4),
                "bottom": round(float(1.0 - pos.y0), 4)
            }
        }
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110, facecolor=fig.get_facecolor(), edgecolor="none")
        plt.close(fig)
        buf.seek(0)
        return buf.getvalue()

    def get_scoped_matrix(self, range_type: str = "30d", reference_date: Optional[str] = None, theme: str = "tokyo-night") -> dict:
        df = self.data_engine.df.copy()
        theme_style = THEME_HEATMAP_STYLES.get(theme, {})
        theme_colors = dict(theme_style.get("palette", {}))
        if "unfilled" in theme_style:
            theme_colors[-2] = theme_style["unfilled"]
        if "unmatched" in theme_style:
            theme_colors[-1] = theme_style["unmatched"]
        palette = {}
        for code, info in CATEGORY_INFO.items():
            palette[str(code)] = {
                "name": info["name"],
                "color": theme_colors.get(code, info["color"]),
            }

        if df.empty:
            return {"dates": [], "bbox": {}, "grid": {}, "category_info": CATEGORY_INFO, "palette": palette}

        all_dates = sorted(df["date"].unique())
        if not all_dates:
            return {"dates": [], "bbox": {}, "grid": {}, "category_info": CATEGORY_INFO, "palette": palette}

        ref_date = reference_date if (reference_date and reference_date in all_dates) else all_dates[-1]

        if range_type == "7d":
            ref_idx = all_dates.index(ref_date)
            start_idx = max(0, ref_idx - 6)
            selected_dates = all_dates[start_idx : ref_idx + 1]
        elif range_type == "14d":
            ref_idx = all_dates.index(ref_date)
            start_idx = max(0, ref_idx - 13)
            selected_dates = all_dates[start_idx : ref_idx + 1]
        elif range_type == "30d":
            ref_idx = all_dates.index(ref_date)
            start_idx = max(0, ref_idx - 29)
            selected_dates = all_dates[start_idx : ref_idx + 1]
        elif range_type == "90d":
            ref_idx = all_dates.index(ref_date)
            start_idx = max(0, ref_idx - 89)
            selected_dates = all_dates[start_idx : ref_idx + 1]
        else:
            selected_dates = all_dates

        sub_df = df[df["date"].isin(selected_dates)]
        matrix_lookup = {}
        for _, row in sub_df.iterrows():
            d = str(row["date"])
            b = int(row["block_index"])
            if d not in matrix_lookup:
                matrix_lookup[d] = {}
            ent = str(row["entry"]) if pd.notna(row["entry"]) else ""
            code = int(row["primary_category_code"]) if pd.notna(row["primary_category_code"]) else -2
            tags = str(row["all_tags_array"]) if pd.notna(row["all_tags_array"]) else ""
            matrix_lookup[d][b] = {
                "entry": ent,
                "code": code,
                "tags": [t for t in tags.split(";") if t]
            }

        date_fmt = load_config().get("heatmap_date_format", "iso_day")
        dates_meta = []
        for d in selected_dates:
            fmt_lbl = self._format_date_label(d, date_fmt)
            try:
                dt_obj = datetime.date.fromisoformat(d)
                dates_meta.append({
                    "date": d,
                    "formatted_label": fmt_lbl,
                    "weekday": dt_obj.strftime("%A"),
                    "weekday_short": dt_obj.strftime("%a")
                })
            except Exception:
                dates_meta.append({"date": d, "formatted_label": fmt_lbl, "weekday": "", "weekday_short": ""})

        bbox = getattr(self, "last_metadata", {}).get("bbox", {
            "left": 0.08, "right": 0.98, "top": 0.05, "bottom": 0.95
        })

        return {
            "range": range_type,
            "dates": dates_meta,
            "bbox": bbox,
            "grid": matrix_lookup,
            "category_info": CATEGORY_INFO,
            "palette": palette
        }


from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initial heatmap generation if not already rendered
    if not os.path.exists(HEATMAP_PATH) and not data_engine.df.empty:
        asyncio.create_task(heatmap_gen.render())
    yield
    # Trigger plugin shutdown handlers
    for inst in plugin_manager.active_instances.values():
        if hasattr(inst, "on_shutdown") and callable(inst.on_shutdown):
            try:
                inst.on_shutdown()
            except Exception:
                pass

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
heatmap_gen = HeatmapGenerator(data_engine, HEATMAP_PATH, debounce_seconds=2.0)

# Initialize Plugin System
plugin_manager = PluginManager(os.path.join(BASE_DIR, "plugins"), CONFIG_FILE)
plugin_manager.initialize(app, data_engine)

class GitSaverProxy:
    """Backwards-compatible proxy routing to active git_sync plugin instance."""
    @property
    def plugin(self):
        return plugin_manager.active_instances.get("git_sync")

    @property
    def status(self):
        p = self.plugin
        return p.status if p else ("idle" if load_config().get("git_sync_enabled", False) else "disabled")

    @property
    def last_sync_time(self):
        p = self.plugin
        return p.last_sync_time if p else None

    @property
    def last_error(self):
        p = self.plugin
        return p.last_error if p else None

    def schedule_sync(self):
        p = self.plugin
        if p and hasattr(p, "schedule_sync"):
            p.schedule_sync()

    async def execute_git_sync(self):
        p = self.plugin
        if p and hasattr(p, "execute_sync_now"):
            return await p.execute_sync_now()
        return False, "Git sync plugin is not active"

    _execute_git_sync = execute_git_sync

git_saver = GitSaverProxy()

@app.get("/static/heatmap.png")
def get_legacy_heatmap_static():
    """Serve heatmap.png from writable DATA_DIR even when static/ is read-only."""
    if not os.path.exists(HEATMAP_PATH) and not data_engine.df.empty:
        heatmap_gen._generate_png()
    if os.path.exists(HEATMAP_PATH):
        return FileResponse(HEATMAP_PATH, media_type="image/png", headers={"Cache-Control": "no-cache, must-revalidate"})
    return Response(content=heatmap_gen._generate_empty_png_bytes(), media_type="image/png")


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

class BatchTagAddRequest(BaseModel):
    tags: List[str]
    category_code: int = Field(..., ge=-1, le=9)
    reclassify_historical: bool = True
    reclassify: Optional[bool] = None

class FindReplaceRequest(BaseModel):
    find_text: str
    replace_text: str
    whole_word_only: bool = True
    case_sensitive: bool = False
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    dry_run: bool = True

class TagEditRequest(BaseModel):
    tag: str
    category_code: int = Field(..., ge=-1, le=9)
    reclassify_historical: bool = True

class HeadlineRequest(BaseModel):
    date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    headline: str

class CourseTargetsRequest(BaseModel):
    targets: Dict[str, float]

class ObsidianSyncRequest(BaseModel):
    date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")


def sync_to_obsidian(date_str: str, engine: DataEngine) -> dict:
    """Delegates to the Obsidian Vault Sync plugin for backwards compatibility."""
    from plugins.obsidian_sync.plugin import perform_sync
    cfg = load_config()
    vault_dir = cfg.get("obsidian_vault_dir") or cfg.get("plugin_settings", {}).get("obsidian_sync", {}).get("vault_dir", "")
    if not cfg.get("obsidian_sync_enabled", False):
        return {
            "success": False,
            "disabled": True,
            "message": "Obsidian sync is currently disabled in Settings (⚙️)."
        }
    return perform_sync(date_str, engine, vault_dir, DATA_DIR)


# --- API Routes ---
@app.get("/")
def get_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "Project Mnemosyne v2 API is running. static/index.html not found."}

@app.get("/api/blocks")
def get_blocks(date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")):
    target_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    blocks = data_engine.get_blocks_for_date(target_date)
    return {
        "date": target_date,
        "blocks": blocks
    }

@app.post("/api/blocks")
async def upsert_blocks(payload: BatchUpdateRequest):
    updates = [u.model_dump() for u in payload.updates]
    updated = await data_engine.upsert_blocks(payload.date, updates)
    
    # Trigger debounced background tasks
    git_saver.schedule_sync()
    heatmap_gen.schedule_render()

    # Dispatch save hook to active plugins
    for u in updated:
        plugin_manager.dispatch_on_block_save(payload.date, u["block_index"], u["entry"], u["primary_category_code"])

    return {
        "status": "success",
        "date": payload.date,
        "updated_count": len(updated),
        "blocks": updated
    }

@app.get("/api/week")
def get_week(
    date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    view: Optional[str] = Query("7d")
):
    target_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    valid_views = {"7d", "4w", "12w", "rolling7", "calendar"}
    raw_view = view.strip() if view and view.strip() in valid_views else "7d"
    view_mode = "7d" if raw_view in ("rolling7", "calendar") else raw_view
    return data_engine.get_week_matrix(target_date, view_mode=view_mode)

@app.get("/api/last-week")
def get_last_week(date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")):
    target_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    return data_engine.get_last_week_comparison(target_date)

@app.get("/api/suggestions")
def get_suggestions(
    date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    block_index: Optional[str] = Query(None),
    q: Optional[str] = Query(None)
):
    target_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    idx = None
    if block_index is not None and str(block_index).strip() != "":
        try:
            val = int(block_index)
            if 0 <= val <= 47:
                idx = val
        except ValueError:
            idx = None
    return data_engine.get_suggestions(date_str=target_date, block_index=idx, q=q)

@app.get("/api/stats")
def get_stats(
    date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    range: Optional[str] = Query("week"),
    start_date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    end_date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
):
    target_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    valid_ranges = {"day", "week", "4w", "12w", "month"}
    range_type = range.strip() if range and range.strip() in valid_ranges else "week"
    s_date = start_date.strip() if start_date and start_date.strip() else None
    e_date = end_date.strip() if end_date and end_date.strip() else None
    return data_engine.get_stats(date_str=target_date, range_type=range_type, start_date=s_date, end_date=e_date)

@app.get("/api/heatmap")
def get_heatmap(
    range: Optional[str] = Query("all"),
    category: Optional[int] = Query(None),
    date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    theme: Optional[str] = Query("tokyo-night")
):
    target_date = date.strip() if date and date.strip() else None
    valid_ranges = {"7d", "14d", "30d", "90d", "all"}
    range_val = range.strip() if range and range.strip() in valid_ranges else "all"
    valid_themes = {
        "tokyo-night", "catppuccin", "nordic-frost", "cyberpunk",
        "warm-earth", "monochrome", "abyss-ocean", "ayu-dark",
        "github-dark", "abyss", "black-ocean"
    }
    theme_val = theme.strip() if theme and theme.strip() in valid_themes else "tokyo-night"

    # If dynamic range, category isolation, or custom theme is requested:
    if range_val != "all" or category is not None or theme_val != "tokyo-night":
        png_bytes = heatmap_gen.generate_scoped_heatmap_bytes(
            range_type=range_val,
            highlight_category=category,
            reference_date=target_date,
            theme=theme_val
        )
        if png_bytes:
            return Response(
                content=png_bytes,
                media_type="image/png",
                headers={
                    "Cache-Control": "no-cache, must-revalidate",
                    "X-Heatmap-Scoped": "true",
                    "X-Heatmap-Theme": theme
                }
            )

    # Default full year view with default tokyo-night theme
    if not os.path.exists(HEATMAP_PATH):
        heatmap_gen._generate_png()
    if os.path.exists(HEATMAP_PATH):
        return FileResponse(
            HEATMAP_PATH,
            media_type="image/png",
            headers={
                "Cache-Control": "no-cache, must-revalidate",
                "X-Heatmap-Version": str(heatmap_gen.version),
                "X-Heatmap-Theme": "tokyo-night"
            }
        )
    empty_png = heatmap_gen._generate_empty_png_bytes(theme=theme_val)
    return Response(
        content=empty_png,
        media_type="image/png",
        headers={"Cache-Control": "no-cache, must-revalidate", "X-Heatmap-Empty": "true"}
    )

@app.get("/api/heatmap/palettes")
def get_heatmap_palettes():
    """Return all available heatmap themes with their color definitions and display names."""
    themes_list = []
    for k, v in THEME_HEATMAP_STYLES.items():
        themes_list.append({
            "id": k,
            "name": v.get("name", k.replace("-", " ").title()),
            "bg": v["bg"],
            "text": v["text"],
            "dim": v["dim"],
            "unfilled": v.get("unfilled", v["bg"]),
            "unmatched": v.get("unmatched", "#565f89"),
            "palette": v.get("palette", {})
        })
    return {"themes": themes_list}

@app.get("/api/heatmap/status")
def get_heatmap_status():
    return {
        "version": heatmap_gen.version,
        "last_generated_time": heatmap_gen.last_generated_time
    }

@app.get("/api/git/status")
def get_git_status():
    cfg = load_config()
    is_enabled = cfg.get("git_sync_enabled", False)
    return {
        "enabled": is_enabled,
        "status": git_saver.status if is_enabled else "disabled",
        "last_sync_time": git_saver.last_sync_time,
        "last_error": git_saver.last_error
    }

@app.post("/api/git/sync")
async def trigger_git_sync():
    cfg = load_config()
    if not cfg.get("git_sync_enabled", False):
        return {
            "enabled": False,
            "status": "disabled",
            "message": "Git auto-save is disabled in Settings to protect private data from public commits."
        }
    await git_saver.execute_git_sync()
    return {
        "enabled": True,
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


class CategoryUpsertRequest(BaseModel):
    code: Optional[int] = None
    name: str = Field(..., min_length=1, max_length=40)
    color: str = Field(..., pattern=r"^#[0-9a-fA-F]{6}$")
    emoji: str = "🏷️"
    description: str = ""


@app.post("/api/categories")
async def upsert_category_endpoint(payload: CategoryUpsertRequest):
    clean_name = payload.name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Category name cannot be empty.")

    if payload.code is not None:
        code = int(payload.code)
        if code in (-2, -1):
            raise HTTPException(status_code=400, detail=f"System category {code} is locked and cannot be modified.")
        if code == 0 and clean_name.lower() != "sleep":
            raise HTTPException(status_code=400, detail="Category 0 (Sleep) cannot be semantically repurposed.")
    else:
        existing_custom = [c for c in CATEGORY_INFO.keys() if c >= 10]
        code = (max(existing_custom) + 1) if existing_custom else 10

    CATEGORY_INFO[code] = {
        "name": clean_name,
        "color": payload.color,
        "emoji": (payload.emoji or "🏷️").strip() or "🏷️",
        "description": payload.description.strip(),
    }
    save_categories(CATEGORY_INFO)
    heatmap_gen.schedule_render()
    return {"success": True, "code": code, "category": CATEGORY_INFO[code], "categories": CATEGORY_INFO}


@app.delete("/api/categories/{code}")
async def delete_category_endpoint(code: int):
    if code in (-2, -1, 0) or code < 10:
        raise HTTPException(status_code=400, detail=f"Built-in or system category {code} cannot be deleted.")
    if code not in CATEGORY_INFO:
        raise HTTPException(status_code=404, detail=f"Category {code} not found.")

    del CATEGORY_INFO[code]
    save_categories(CATEGORY_INFO)

    # Reassign tags in tags_custom.json and TAG_TO_CATEGORY to -1
    custom_tags = load_custom_tags()
    changed_tags = False
    for t_name, c_code in list(custom_tags.items()):
        if c_code == code:
            custom_tags[t_name] = -1
            changed_tags = True
    if changed_tags:
        save_custom_tags(custom_tags)

    for t_name, c_code in list(TAG_TO_CATEGORY.items()):
        if c_code == code:
            TAG_TO_CATEGORY[t_name] = -1

    async with data_engine.lock:
        if not data_engine.df.empty:
            mask = data_engine.df["primary_category_code"] == code
            if mask.any():
                data_engine.df.loc[mask, "primary_category_code"] = -1
                temp_csv = data_engine.csv_path + ".tmp"
                data_engine.df.to_csv(temp_csv, index=False)
                os.replace(temp_csv, data_engine.csv_path)

    heatmap_gen.schedule_render()
    return {"success": True, "deleted_code": code, "categories": CATEGORY_INFO}

@app.get("/api/top-tags")
def get_top_tags(
    limit: Optional[int] = Query(10),
    days: Optional[int] = Query(30),
    date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
):
    target_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    lim = limit if limit is not None and 1 <= limit <= 50 else 10
    d = days if days is not None and 1 <= days <= 365 else 30
    return {
        "tags": data_engine.get_top_tags(limit=lim, days=d, reference_date=target_date)
    }

@app.get("/api/tags/directory")
def get_tag_directory():
    return data_engine.get_tag_directory()

@app.post("/api/tags/edit")
async def edit_tag(payload: TagEditRequest):
    clean_tag = payload.tag.lstrip("#").strip().lower()
    if not clean_tag:
        raise HTTPException(status_code=400, detail="Tag name cannot be empty")
    
    updated_count = data_engine.reclassify_tag(
        tag=clean_tag,
        category_code=payload.category_code,
        reclassify_historical=payload.reclassify_historical
    )
    
    # Trigger debounced re-renders & sync
    heatmap_gen.schedule_render()
    git_saver.schedule_sync()
    
    cat_info = CATEGORY_INFO.get(payload.category_code, CATEGORY_INFO[-1])
    return {
        "success": True,
        "tag": clean_tag,
        "category_code": payload.category_code,
        "category_name": cat_info["name"],
        "category_color": cat_info["color"],
        "updated_blocks_count": updated_count
    }

@app.get("/api/tags/custom")
def get_custom_tags():
    return {
        "custom_tags": load_custom_tags()
    }

@app.delete("/api/tags/custom/{tag}")
async def delete_custom_tag(tag: str, reclassify: bool = Query(True)):
    clean_tag = tag.lstrip("#").strip().lower()
    if not clean_tag:
        raise HTTPException(status_code=400, detail="Tag name cannot be empty")
        
    updated_count = data_engine.remove_custom_tag(clean_tag, reclassify_historical=reclassify)
    heatmap_gen.schedule_render()
    git_saver.schedule_sync()
    
    restored_code = TAG_TO_CATEGORY.get(clean_tag, -1)
    cat_info = CATEGORY_INFO.get(restored_code, CATEGORY_INFO[-1])
    return {
        "success": True,
        "tag": clean_tag,
        "restored_category_code": restored_code,
        "restored_category_name": cat_info["name"],
        "updated_blocks_count": updated_count
    }

@app.post("/api/tags/batch")
async def batch_add_tags(payload: BatchTagAddRequest):
    reclass = payload.reclassify if payload.reclassify is not None else payload.reclassify_historical
    updated_count = data_engine.batch_reclassify_tags(
        tags=payload.tags,
        category_code=payload.category_code,
        reclassify_historical=reclass
    )
    if updated_count > 0:
        heatmap_gen.schedule_render()
        git_saver.schedule_sync()
    
    cat_info = CATEGORY_INFO.get(payload.category_code, CATEGORY_INFO[-1])
    return {
        "success": True,
        "tags_added": payload.tags,
        "tags_count": len(payload.tags),
        "category_code": payload.category_code,
        "category_name": cat_info["name"],
        "category_color": cat_info["color"],
        "updated_blocks_count": updated_count
    }

@app.post("/api/tools/find-replace")
async def find_replace(payload: FindReplaceRequest):
    result = data_engine.find_and_replace(
        find_text=payload.find_text,
        replace_text=payload.replace_text,
        whole_word_only=payload.whole_word_only,
        case_sensitive=payload.case_sensitive,
        start_date=payload.start_date,
        end_date=payload.end_date,
        dry_run=payload.dry_run
    )
    if not payload.dry_run and result.get("count", 0) > 0:
        heatmap_gen.schedule_render()
        git_saver.schedule_sync()

    return result

@app.get("/api/heatmap/matrix")
def get_heatmap_matrix(
    range: Optional[str] = Query("30d"),
    date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    theme: Optional[str] = Query("tokyo-night")
):
    target_date = date.strip() if date and date.strip() else None
    valid_ranges = {"7d", "14d", "30d", "90d", "all"}
    range_val = range.strip() if range and range.strip() in valid_ranges else "30d"
    return heatmap_gen.get_scoped_matrix(range_type=range_val, reference_date=target_date, theme=theme or "tokyo-night")

@app.get("/analytics/search")
def analytics_search(
    tag: Optional[str] = Query(None, description="Search by tag, e.g. cs, math, odyssey"),
    category: Optional[int] = Query(None, description="Filter by category code (0-9, -1)"),
    start_date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    end_date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    q: Optional[str] = Query(None, description="Full text entry search")
):
    s_date = start_date.strip() if start_date and start_date.strip() else None
    e_date = end_date.strip() if end_date and end_date.strip() else None
    return data_engine.search(
        tag=tag,
        category=category,
        start_date=s_date,
        end_date=e_date,
        query=q
    )

@app.get("/api/headline")
def get_headline(date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")):
    target_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    headlines = load_headlines()
    return {"date": target_date, "headline": headlines.get(target_date, "")}

@app.post("/api/headline")
async def save_headline_endpoint(payload: HeadlineRequest):
    headlines = load_headlines()
    clean_headline = payload.headline.strip()
    if clean_headline:
        headlines[payload.date] = clean_headline
    else:
        headlines.pop(payload.date, None)
    save_headlines(headlines)
    git_saver.schedule_sync()
    return {"success": True, "date": payload.date, "headline": clean_headline}

@app.get("/api/chronobiology")
def get_chronobiology_endpoint(
    days: Optional[int] = Query(30),
    date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
):
    ref_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    d = days if days is not None and 0 <= days <= 365 else 30
    return data_engine.get_chronobiology(days=d, reference_date=ref_date)

# --- Plugin Management Routes ---
class PluginToggleRequest(BaseModel):
    plugin_id: str
    enabled: bool

class PluginSettingsRequest(BaseModel):
    plugin_id: str
    settings: Dict[str, Any]

@app.get("/api/plugins")
def get_plugins_endpoint():
    return {"plugins": plugin_manager.get_plugin_list()}

@app.post("/api/plugins/toggle")
def toggle_plugin_endpoint(payload: PluginToggleRequest):
    success = plugin_manager.toggle_plugin(payload.plugin_id, payload.enabled)
    return {"success": success, "plugin_id": payload.plugin_id, "enabled": payload.enabled}

@app.post("/api/plugins/settings")
def save_plugin_settings_endpoint(payload: PluginSettingsRequest):
    success = plugin_manager.save_plugin_settings(payload.plugin_id, payload.settings)
    return {"success": success, "plugin_id": payload.plugin_id, "settings": payload.settings}

class SettingsRequest(BaseModel):
    obsidian_vault_dir: str = ""
    obsidian_sync_enabled: bool = False
    git_sync_enabled: bool = False
    heatmap_date_format: str = "iso_day"

@app.get("/api/settings")
def get_settings_endpoint():
    cfg = load_config()
    vault_dir = cfg.get("obsidian_vault_dir", "").strip()
    if not vault_dir:
        vault_dir = cfg.get("plugin_settings", {}).get("obsidian_sync", {}).get("vault_dir", "").strip()
    vault_exists = bool(vault_dir and os.path.isdir(vault_dir))

    total_records = len(data_engine.df) if (data_engine and hasattr(data_engine, "df")) else 0
    date_range = {}
    if total_records > 0 and "date" in data_engine.df.columns:
        dates = data_engine.df["date"].dropna().unique()
        if len(dates) > 0:
            date_range = {"start": str(min(dates)), "end": str(max(dates))}

    return {
        "obsidian_vault_dir": vault_dir,
        "obsidian_sync_enabled": bool(cfg.get("obsidian_sync_enabled", False)),
        "obsidian_vault_exists": vault_exists,
        "git_sync_enabled": bool(cfg.get("git_sync_enabled", False)),
        "heatmap_date_format": cfg.get("heatmap_date_format", "iso_day"),
        "is_sample_data": bool(cfg.get("is_sample_data", False)),
        "data_dir": DATA_DIR,
        "data_file_exists": os.path.exists(CSV_PATH),
        "total_log_records": total_records,
        "date_range": date_range
    }

@app.post("/api/settings")
def save_settings_endpoint(payload: SettingsRequest):
    current = load_config()
    current["obsidian_vault_dir"] = payload.obsidian_vault_dir.strip()
    current["obsidian_sync_enabled"] = bool(payload.obsidian_sync_enabled)
    current["git_sync_enabled"] = bool(payload.git_sync_enabled)
    valid_fmts = {"iso_day", "short_md", "day_mon", "weekday_d", "iso"}
    if payload.heatmap_date_format in valid_fmts:
        current["heatmap_date_format"] = payload.heatmap_date_format
    save_config(current)

    # Synchronize with plugin manager state
    plugin_manager.toggle_plugin("obsidian_sync", payload.obsidian_sync_enabled)
    plugin_manager.save_plugin_settings("obsidian_sync", {"vault_dir": payload.obsidian_vault_dir.strip()})
    plugin_manager.toggle_plugin("git_sync", payload.git_sync_enabled)

    vault_dir = current["obsidian_vault_dir"]
    vault_exists = bool(vault_dir and os.path.isdir(vault_dir))

    return {
        "success": True,
        "settings": {
            "obsidian_vault_dir": vault_dir,
            "obsidian_sync_enabled": current["obsidian_sync_enabled"],
            "obsidian_vault_exists": vault_exists,
            "git_sync_enabled": current["git_sync_enabled"]
        }
    }

@app.get("/api/export/backup")
def export_backup_endpoint():
    if not os.path.exists(CSV_PATH):
        raise HTTPException(status_code=404, detail="time_logs.csv not found")
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    return FileResponse(
        CSV_PATH,
        media_type="text/csv",
        filename=f"mnemosyne_backup_{timestamp}.csv"
    )


class DataResetRequest(BaseModel):
    keep_tags: bool = True


@app.post("/api/data/reset")
async def reset_data_endpoint(payload: Optional[DataResetRequest] = None):
    keep_tags = payload.keep_tags if payload is not None else True
    os.makedirs(BACKUPS_DIR, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUPS_DIR, f"pre_reset_{timestamp}.csv")

    async with data_engine.lock:
        if os.path.exists(CSV_PATH):
            shutil.copyfile(CSV_PATH, backup_path)

        # Atomically overwrite time_logs.csv with 6-column header only
        tmp_csv = CSV_PATH + ".tmp"
        with open(tmp_csv, "w", encoding="utf-8", newline="") as f:
            f.write("date,block_index,time_label,entry,primary_category_code,all_tags_array\n")
        os.replace(tmp_csv, CSV_PATH)

        # Reset headlines.json and course_targets.json
        for json_path in (HEADLINES_FILE, COURSE_TARGETS_FILE):
            tmp_j = json_path + ".tmp"
            with open(tmp_j, "w", encoding="utf-8") as f:
                json.dump({}, f, indent=2)
            os.replace(tmp_j, json_path)

        if not keep_tags:
            tmp_t = TAGS_CUSTOM_FILE + ".tmp"
            with open(tmp_t, "w", encoding="utf-8") as f:
                json.dump({}, f, indent=2)
            os.replace(tmp_t, TAGS_CUSTOM_FILE)

        # Update config is_sample_data = False
        cfg = load_config()
        cfg["is_sample_data"] = False
        save_config(cfg)

        # Reload DataEngine in memory & remove stale heatmap PNG
        data_engine.load()
        if os.path.exists(HEATMAP_PATH):
            try:
                os.remove(HEATMAP_PATH)
            except OSError:
                pass

    return {
        "success": True,
        "keep_tags": keep_tags,
        "backup_path": backup_path,
        "is_sample_data": False
    }


@app.post("/api/import/backup")
async def import_backup_endpoint(file: UploadFile = File(...)):
    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Uploaded file must be UTF-8 encoded CSV.")

    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    expected_header = ["date", "block_index", "time_label", "entry", "primary_category_code", "all_tags_array"]
    if not rows or [c.strip() for c in rows[0]] != expected_header:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid CSV header. Expected: {','.join(expected_header)}"
        )

    for idx, r in enumerate(rows[1:], start=2):
        if len(r) != 6:
            raise HTTPException(status_code=400, detail=f"Row {idx} does not have 6 columns.")
        try:
            b_idx = int(r[1])
            if not (0 <= b_idx <= 47):
                raise ValueError()
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Row {idx} has invalid block_index '{r[1]}' (must be 0..47).")

    os.makedirs(BACKUPS_DIR, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUPS_DIR, f"pre_import_{timestamp}.csv")

    async with data_engine.lock:
        if os.path.exists(CSV_PATH):
            shutil.copyfile(CSV_PATH, backup_path)

        tmp_csv = CSV_PATH + ".tmp"
        with open(tmp_csv, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(expected_header)
            writer.writerows(rows[1:])
        os.replace(tmp_csv, CSV_PATH)

        cfg = load_config()
        cfg["is_sample_data"] = False
        save_config(cfg)

        data_engine.load()
        heatmap_gen._generate_png()

    return {
        "success": True,
        "imported_rows": len(rows) - 1,
        "backup_path": backup_path,
        "is_sample_data": False
    }


@app.get("/api/system/diagnostics")
def get_system_diagnostics():
    cfg = load_config()
    vault_dir = (
        cfg.get("obsidian_vault_dir", "").strip()
        or cfg.get("plugin_settings", {}).get("obsidian_sync", {}).get("vault_dir", "").strip()
    )
    total_rows = len(data_engine.df) if (data_engine and hasattr(data_engine, "df")) else 0
    return {
        "app_name": "Nemo (Project Mnemosyne)",
        "app_version": APP_VERSION,
        "os": platform.platform(),
        "python_version": sys.version.split()[0],
        "data_files": {
            "time_logs_csv": os.path.exists(CSV_PATH),
            "time_logs_rows": total_rows,
            "categories_json": os.path.exists(CATEGORIES_FILE),
            "tags_custom_json": os.path.exists(TAGS_CUSTOM_FILE),
            "headlines_json": os.path.exists(HEADLINES_FILE),
            "config_json": os.path.exists(CONFIG_FILE),
        },
        "active_plugins": sorted(list(plugin_manager.active_instances.keys())),
        "vault_configured": bool(vault_dir),
        "vault_exists": bool(vault_dir and os.path.isdir(vault_dir)),
        "is_sample_data": bool(cfg.get("is_sample_data", False)),
    }

@app.get("/api/stats/extended")
def get_extended_stats_endpoint(
    days: Optional[int] = Query(30),
    date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    start_date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    end_date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
):
    ref_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
    d = days if days is not None and 0 <= days <= 365 else 30
    s_date = start_date.strip() if start_date and start_date.strip() else None
    e_date = end_date.strip() if end_date and end_date.strip() else None
    return data_engine.get_extended_stats(days=d, reference_date=ref_date, start_date=s_date, end_date=e_date)

RELEASES_METADATA = [
    {
        "version": "2.7.0",
        "codename": "Erato",
        "sub_codename": "Nemo",
        "date": "2026-12-10",
        "title": "Zero-Terminal Desktop App & Public '27 Launch",
        "summary": "Standalone zero-terminal desktop wrapper via pywebview and PyInstaller, persistent WebView localStorage, OS AppData storage isolation, and automated cross-platform GitHub Release builds.",
        "icon": "🚀",
        "muse_domain": "The Muse of Lyric Poetry, Clarity & Public Expression",
        "highlights": [
            "Zero-Terminal Native Desktop App (desktop.py + pywebview)",
            "Frozen-app path resolution separating read-only bundle assets from OS AppData storage",
            "Silent Windows launcher (run_silent.vbs) & --desktop flag in run.py / run.sh",
            "PyInstaller --onedir spec (mnemosyne.spec) for fast cold starts",
            "Automated Windows, macOS, and Linux GitHub Release builds (.github/workflows/release.yml)"
        ]
    },
    {
        "version": "2.6.0",
        "codename": "Terpsichore",
        "sub_codename": "Lyra",
        "date": "2026-12-09",
        "title": "Custom Categories, Sample Data Reset & Day-1 Resilience",
        "summary": "User-defined editable categories with dynamic heatmap integration, Clean Slate sample data reset with automatic backups, CSV backup import, zero-state UI resilience, and in-app diagnostics.",
        "icon": "🎨",
        "muse_domain": "The Muse of Dance, Rhythm & Adaptive Form",
        "highlights": [
            "Custom & Editable Categories (POST/DELETE /api/categories) with dynamic HeatmapGenerator support",
            "Clean Slate Sample Data Reset banner & POST /api/data/reset with pre-reset backups",
            "CSV Backup Import (POST /api/import/backup) with 6-column schema validation",
            "Zero-State / Day-1 Resilience across analytics, heatmaps, and plugins",
            "In-App System Diagnostics (GET /api/system/diagnostics) & copyable report"
        ]
    },
    {
        "version": "2.5.0",
        "codename": "Euterpe",
        "sub_codename": "Altair",
        "date": "2026-12-08",
        "title": "Nemo UI, 3-Zone Split-Dock & Modular Plugin System",
        "summary": "Rebranded UI as Nemo · Project Mnemosyne, added the 3-Zone Split-Dock workspace, VS Code-style Command Palette (Ctrl+K), consolidated 7-Plugin architecture including Academic Hub, and de-personalized sample defaults.",
        "icon": "🧩",
        "muse_domain": "The Muse of Harmony, Modular Composition & Flow",
        "highlights": [
            "Modular 7-Plugin System (academic_hub, timetable_sync, calendar_horizons, circadian_sleep, tag_macros, obsidian_sync, gdrive_backup)",
            "3-Zone Split-Dock Workspace (dock.js) with collapsible sidebars & drag-and-drop panes",
            "Command Palette (palette.js, Ctrl+K) for instant navigation, themes, and plugin actions",
            "Unified Academic Hub plugin combining course targets, pacing, and timetable tools",
            "De-personalized sample templates and Nemo UI branding"
        ]
    },
    {
        "version": "2.4",
        "codename": "Calliope",
        "sub_codename": "Vega",
        "date": "2026-11-06",
        "title": "The Decoupled & Open-Source Architecture",
        "summary": "Isolated private user data directory (data/), cold-start zero-config auto-seeding with sample student datasets, in-app Obsidian Vault configuration modal, and public distribution readiness.",
        "icon": "🏛️",
        "muse_domain": "The Muse of Epic Poetry, Master Narrative & Architectural Harmony",
        "highlights": [
            "Encapsulated local runtime database in .gitignored data/ directory",
            "Zero-config auto-seeding engine populating data/ from defaults/ on fresh clone",
            "Comprehensive 30-day realistic sample dataset & starter templates",
            "Decoupled Obsidian vault integration with in-app Settings modal (⚙️)",
            "System configuration API (/api/settings) with live path verification",
            "Sanitized Git repository architecture for public open-source release"
        ]
    },
    {
        "version": "2.3",
        "codename": "Polyhymnia",
        "sub_codename": "Polaris",
        "date": "2026-11-05",
        "title": "The Observability & Deep Work Release",
        "summary": "Deep Work vs Shallow ratios, Sleep Regularity Index (SRI), Day-of-Week historical rhythms, Diurnal quadrant analytics, rich interactive hover tooltips across all telemetry, and intuitive recurring timetable manager.",
        "icon": "✨",
        "muse_domain": "The Muse of Sacred Eloquence, In-Depth Memory & Deep Contemplation",
        "highlights": [
            "Deep Work vs Shallow Work ratio & Focus Density metrics",
            "Sleep Regularity Index (SRI) circadian stability score (0-100%)",
            "Day-of-Week Focus Rhythm identifying Power Days vs Recharge Days",
            "Diurnal Quadrants (Late Night, Morning, Afternoon, Evening) distribution",
            "Universal interactive hover tooltips across all analytics with scientific definitions",
            "One-click SNU course slot buttons in the University Timetable builder",
            "Release Lore & About System"
        ]
    },
    {
        "version": "2.2",
        "codename": "Urania",
        "sub_codename": "Hyperion",
        "date": "2026-11-04",
        "title": "The Circadian & Academic Power-User Engine",
        "summary": "University timetable templates with ghost infill overlay, Coursework pacing targets, Chronobiology circadian analytics, Vim modal navigation, and Obsidian vault direct sync.",
        "icon": "🌌",
        "muse_domain": "The Muse of Astronomy, Celestial Patterns & Mathematics",
        "highlights": [
            "University Timetable Templates & Ghost Infill on empty blocks",
            "Coursework Pacing & Target Allocator for semester courses",
            "Chronobiology: Sleep Midpoint (circular mean), Social Jetlag, Chronotype",
            "Vim Modal Grid Navigation (NORMAL / INSERT / VISUAL, j/k, h/l, yy, p, x, :w)",
            "Obsidian Vault Direct Sync into 07_Journals daily notes"
        ]
    },
    {
        "version": "2.1",
        "codename": "Thalia",
        "sub_codename": "Astraea",
        "date": "2026-11-03",
        "title": "The Custom Taxonomy & Precision Release",
        "summary": "Universal viewport-aware autocomplete, Tag Directory, Custom University Course Taxonomies, Find & Replace engine, and 6 global VS Code themes with macOS frosted glass.",
        "icon": "🎭",
        "muse_domain": "The Muse of Radiance, Flourishing Wit & Elegance",
        "highlights": [
            "Universal Viewport-Aware Autocomplete with 30-day recency filter",
            "Tag Directory with Category Folders and Custom Badges",
            "Batch Tag Registration for semester courses (#csd1001, #mat1003, etc.)",
            "Integrated Find & Replace Engine with preview counts",
            "6 VS Code Themes & macOS Frosted Glass Wallpaper Engine"
        ]
    },
    {
        "version": "2.0",
        "codename": "Clio",
        "sub_codename": "Primus",
        "date": "2026-10-14",
        "title": "The Genesis of Local Memory",
        "summary": "The foundational transition from cloud Google Sheets to a standalone high-speed local FastAPI web application with atomic CSV upserts, background Git versioning, and Seaborn heatmaps.",
        "icon": "📜",
        "muse_domain": "The Muse of History, Archival Records & Longitudinal Memory",
        "highlights": [
            "Migration of 340+ days (16,320+ blocks) into a 6-column flat CSV schema",
            "Atomic single-cell and drag-to-select multi-cell upsert engine",
            "Debounced background Git auto-push worker",
            "Longitudinal 48-block Seaborn Heatmap with 7 curated palettes",
            "Responsive 4-pane desktop workspace with Tokyo Night Dark styling"
        ]
    }
]

@app.get("/api/system/releases")
def get_releases_endpoint():
    latest = RELEASES_METADATA[0]
    return {
        "current_version": APP_VERSION,
        "current_codename": latest["codename"],
        "current_sub_codename": latest["sub_codename"],
        "releases": RELEASES_METADATA
    }
