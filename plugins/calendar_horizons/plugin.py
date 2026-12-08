"""
Calendar Horizons Plugin (Month View & Year At A Glance / YAAG) for Project Mnemosyne.
Provides high-speed Pandas aggregations for Month Calendar barcode tiles and 365-day YAAG pixel matrices.
"""
import os
import json
import calendar
import datetime
import collections
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, HTTPException, Query

from plugins.base import BasePlugin

CATEGORY_META = {
    -2: {"name": "Unfilled", "color": "#24283b"},
    -1: {"name": "Unmatched", "color": "#565f89"},
    0: {"name": "Sleep", "color": "#3d59a1"},
    1: {"name": "Study", "color": "#e0af68"},
    2: {"name": "School", "color": "#bb9af7"},
    3: {"name": "Projects", "color": "#7aa2f7"},
    4: {"name": "Exercise", "color": "#9ece6a"},
    5: {"name": "Social", "color": "#f7768e"},
    6: {"name": "Rest & Recuperation", "color": "#7dcfff"},
    7: {"name": "Chores", "color": "#ff9e64"},
    8: {"name": "Travel", "color": "#2ac3de"},
    9: {"name": "Miscellaneous", "color": "#a9b1d6"}
}


def _load_headlines(data_dir: str) -> Dict[str, str]:
    path = os.path.join(data_dir, "headlines.json")
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}


class CalendarHorizonsPlugin(BasePlugin):
    def __init__(self, manifest: Optional[Dict[str, Any]] = None):
        super().__init__(manifest)
        self.config: Dict[str, Any] = {}
        self.data_engine: Any = None
        self.data_dir: str = "data"
        self._active: bool = False

    def register(self, app: FastAPI, data_engine: Any, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> None:
        self.data_engine = data_engine
        self.config = {
            "week_start": plugin_config.get("week_start", "Monday"),
            "yaag_color_mode": plugin_config.get("yaag_color_mode", "category")
        }
        self.data_dir = getattr(
            data_engine,
            "data_dir",
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
        )
        self._active = True

        @app.get("/api/plugins/calendar_horizons/month")
        def get_month_horizon(
            year: Optional[int] = Query(None, ge=1970, le=2100),
            month: Optional[int] = Query(None, ge=1, le=12)
        ):
            if not self._active:
                raise HTTPException(status_code=403, detail="Calendar Horizons plugin is disabled.")
            today = datetime.date.today()
            target_year = year or today.year
            target_month = month or today.month
            return self._build_month_payload(target_year, target_month)

        @app.get("/api/plugins/calendar_horizons/year")
        def get_year_horizon(
            year: Optional[int] = Query(None, ge=1970, le=2100)
        ):
            if not self._active:
                raise HTTPException(status_code=403, detail="Calendar Horizons plugin is disabled.")
            target_year = year or datetime.date.today().year
            return self._build_year_payload(target_year)

    def on_settings_update(self, new_config: Dict[str, Any]) -> None:
        self.config.update(new_config)

    def on_shutdown(self) -> None:
        self._active = False

    def _build_month_payload(self, year: int, month: int) -> Dict[str, Any]:
        num_days = calendar.monthrange(year, month)[1]
        start_str = f"{year:04d}-{month:02d}-01"
        end_str = f"{year:04d}-{month:02d}-{num_days:02d}"

        df = self.data_engine.df
        scoped = df[(df["date"] >= start_str) & (df["date"] <= end_str)] if not df.empty else df
        headlines = _load_headlines(self.data_dir)

        day_map: Dict[str, Dict[int, int]] = collections.defaultdict(dict)
        if not scoped.empty:
            for row in scoped.itertuples(index=False):
                entry_str = str(row.entry) if row.entry is not None else ""
                if entry_str.strip() and str(entry_str).lower() != "nan":
                    day_map[str(row.date)][int(row.block_index)] = int(row.primary_category_code)

        days_list: List[Dict[str, Any]] = []
        total_month_hours = 0.0
        active_days = 0

        for d in range(1, num_days + 1):
            dt = datetime.date(year, month, d)
            d_str = dt.isoformat()
            blocks_dict = day_map.get(d_str, {})
            barcode = [blocks_dict.get(i, -2) for i in range(48)]
            filled = len(blocks_dict)
            hours = round(filled * 0.5, 1)
            coverage_pct = round((filled / 48.0) * 100.0, 1)

            if filled > 0:
                active_days += 1
                total_month_hours += hours

            # Dominant awake category (prefer non-sleep if available, else sleep)
            awake_cats = [c for c in blocks_dict.values() if c not in (-2, 0)]
            awake_counts = collections.Counter(awake_cats)
            if awake_counts:
                dom_cat = awake_counts.most_common(1)[0][0]
            elif blocks_dict:
                dom_cat = collections.Counter(blocks_dict.values()).most_common(1)[0][0]
            else:
                dom_cat = -2

            top_categories = []
            for code, cnt in awake_counts.most_common(3):
                c_meta = CATEGORY_META.get(code, CATEGORY_META[-1])
                top_categories.append({
                    "name": c_meta["name"],
                    "color": c_meta["color"],
                    "hours": round(cnt * 0.5, 1),
                })

            dom_meta = CATEGORY_META.get(dom_cat, CATEGORY_META[-1])

            days_list.append({
                "date": d_str,
                "day": d,
                "weekday": dt.weekday(),  # 0=Mon..6=Sun
                "headline": headlines.get(d_str, ""),
                "logged_blocks": filled,
                "logged_hours": hours,
                "coverage_pct": coverage_pct,
                "dominant_category_code": dom_cat,
                "dominant_category_name": dom_meta["name"],
                "dominant_category_color": dom_meta["color"],
                "top_categories": top_categories,
                "barcode": barcode
            })

        return {
            "year": year,
            "month": month,
            "month_name": calendar.month_name[month],
            "first_weekday": datetime.date(year, month, 1).weekday(),  # 0=Mon..6=Sun
            "num_days": num_days,
            "week_start": self.config.get("week_start", "Monday"),
            "days": days_list,
            "category_meta": CATEGORY_META,
            "month_stats": {
                "total_hours": round(total_month_hours, 1),
                "active_days": active_days,
                "avg_daily_hours": round(total_month_hours / active_days, 1) if active_days > 0 else 0.0
            }
        }

    def _build_year_payload(self, year: int) -> Dict[str, Any]:
        start_str = f"{year:04d}-01-01"
        end_str = f"{year:04d}-12-31"
        df = self.data_engine.df
        headlines = _load_headlines(self.data_dir)

        available_years = sorted(
            list({int(str(d)[:4]) for d in df["date"].unique() if len(str(d)) >= 4} | {datetime.date.today().year, year})
        ) if not df.empty else [year]

        scoped = df[(df["date"] >= start_str) & (df["date"] <= end_str)] if not df.empty else df

        day_cats: Dict[str, List[int]] = collections.defaultdict(list)
        if not scoped.empty:
            for row in scoped.itertuples(index=False):
                entry_str = str(row.entry) if row.entry is not None else ""
                if entry_str.strip() and str(entry_str).lower() != "nan":
                    day_cats[str(row.date)].append(int(row.primary_category_code))

        days_map: Dict[str, Dict[str, Any]] = {}
        total_hours = 0.0
        active_days = 0
        longest_streak = 0
        current_streak = 0
        cat_totals: Dict[int, int] = collections.Counter()

        curr = datetime.date(year, 1, 1)
        end_dt = datetime.date(year, 12, 31)
        while curr <= end_dt:
            d_str = curr.isoformat()
            cats = day_cats.get(d_str, [])
            filled = len(cats)
            hours = round(filled * 0.5, 1)

            if filled > 0:
                active_days += 1
                total_hours += hours
                current_streak += 1
                if current_streak > longest_streak:
                    longest_streak = current_streak
                for c in cats:
                    if c != 0:
                        cat_totals[c] += 1
            else:
                current_streak = 0

            awake_cats = [c for c in cats if c not in (-2, 0)]
            awake_counts = collections.Counter(awake_cats)
            if awake_counts:
                dom_cat = awake_counts.most_common(1)[0][0]
            elif cats:
                dom_cat = collections.Counter(cats).most_common(1)[0][0]
            else:
                dom_cat = -2

            top_categories = []
            for code, cnt in awake_counts.most_common(3):
                c_meta = CATEGORY_META.get(code, CATEGORY_META[-1])
                top_categories.append({
                    "name": c_meta["name"],
                    "color": c_meta["color"],
                    "hours": round(cnt * 0.5, 1),
                })

            deep_work_hours = round(sum(1 for c in cats if c in (1, 2, 3)) * 0.5, 1)
            sleep_hours = round(sum(1 for c in cats if c == 0) * 0.5, 1)

            dom_meta = CATEGORY_META.get(dom_cat, CATEGORY_META[-1])
            days_map[d_str] = {
                "date": d_str,
                "weekday": curr.strftime("%A"),
                "logged_blocks": filled,
                "logged_hours": hours,
                "deep_work_hours": deep_work_hours,
                "sleep_hours": sleep_hours,
                "dominant_category_code": dom_cat,
                "dominant_category_name": dom_meta["name"],
                "dominant_category_color": dom_meta["color"],
                "top_categories": top_categories,
                "headline": headlines.get(d_str, "")
            }
            curr += datetime.timedelta(days=1)

        top_cat_name = "None"
        if cat_totals:
            top_code = cat_totals.most_common(1)[0][0]
            top_cat_name = CATEGORY_META.get(top_code, {}).get("name", "Other")

        return {
            "year": year,
            "available_years": available_years,
            "default_color_mode": self.config.get("yaag_color_mode", "category"),
            "days": days_map,
            "category_meta": CATEGORY_META,
            "year_stats": {
                "total_hours": round(total_hours, 1),
                "active_days": active_days,
                "longest_streak": longest_streak,
                "top_category": top_cat_name
            }
        }


Plugin = CalendarHorizonsPlugin
