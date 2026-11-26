"""
Sleep Regularity & Chronotype Lab Plugin for Project Mnemosyne.
Computes Sleep Regularity Index (SRI), social jetlag, sleep debt, and nightly 24h sleep ribbons.
"""
import datetime
import collections
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, HTTPException, Query

from plugins.base import BasePlugin


class CircadianSleepPlugin(BasePlugin):
    def __init__(self, manifest: Optional[Dict[str, Any]] = None):
        super().__init__(manifest)
        self.config: Dict[str, Any] = {}
        self.data_engine: Any = None
        self._active: bool = False

    def register(self, app: FastAPI, data_engine: Any, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> None:
        self.data_engine = data_engine
        self.config = {
            "target_sleep_hours": float(plugin_config.get("target_sleep_hours", 7.5)),
            "analysis_window_days": str(plugin_config.get("analysis_window_days", "30"))
        }
        self._active = True

        @app.get("/api/plugins/circadian_sleep/summary")
        def get_sleep_lab_summary(
            days: Optional[int] = Query(None, ge=7, le=365),
            date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
        ):
            if not self._active:
                raise HTTPException(status_code=403, detail="Sleep Regularity & Chronotype Lab plugin is disabled.")
            window_days = days if days is not None else int(self.config.get("analysis_window_days", 30))
            ref_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
            return self._build_sleep_summary(window_days, ref_date)

    def on_settings_update(self, new_config: Dict[str, Any]) -> None:
        if "target_sleep_hours" in new_config:
            try:
                new_config["target_sleep_hours"] = float(new_config["target_sleep_hours"])
            except (TypeError, ValueError):
                new_config["target_sleep_hours"] = 7.5
        self.config.update(new_config)

    def on_shutdown(self) -> None:
        self._active = False

    def _build_sleep_summary(self, days: int, ref_date: str) -> Dict[str, Any]:
        chrono = self.data_engine.get_chronobiology(days=days, reference_date=ref_date)
        ext = self.data_engine.get_extended_stats(days=days, reference_date=ref_date)

        target_h = float(self.config.get("target_sleep_hours", 7.5))

        try:
            ref_dt = datetime.date.fromisoformat(ref_date)
        except Exception:
            ref_dt = datetime.date.today()

        start_dt = ref_dt - datetime.timedelta(days=days - 1)
        start_str = start_dt.isoformat()
        end_str = ref_dt.isoformat()

        df = self.data_engine.df
        scoped = df[(df["date"] >= start_str) & (df["date"] <= end_str)] if not df.empty else df

        # Build 48-block sleep masks per day (0=awake, 1=sleep, 2=nap)
        day_masks: Dict[str, List[int]] = {}
        for i in range(days):
            d_str = (start_dt + datetime.timedelta(days=i)).isoformat()
            day_masks[d_str] = [0] * 48

        if not scoped.empty:
            for row in scoped.itertuples(index=False):
                d_str = str(row.date)
                if d_str not in day_masks:
                    continue
                b_idx = int(row.block_index)
                if not (0 <= b_idx < 48):
                    continue
                cat_code = int(row.primary_category_code)
                entry_lower = str(row.entry or "").lower()
                if cat_code == 0 or "#sleep" in entry_lower or "#nap" in entry_lower:
                    is_nap = "#nap" in entry_lower and "#sleep" not in entry_lower
                    day_masks[d_str][b_idx] = 2 if is_nap else 1

        nightly_timeline = []
        total_sleep_blocks = 0
        total_nap_blocks = 0
        days_with_sleep = 0

        for i in range(days):
            curr_dt = start_dt + datetime.timedelta(days=i)
            d_str = curr_dt.isoformat()
            mask = day_masks[d_str]
            s_cnt = sum(1 for v in mask if v == 1)
            n_cnt = sum(1 for v in mask if v == 2)
            if s_cnt + n_cnt > 0:
                days_with_sleep += 1
            total_sleep_blocks += s_cnt
            total_nap_blocks += n_cnt

            nightly_timeline.append({
                "date": d_str,
                "weekday_short": curr_dt.strftime("%a"),
                "sleep_hours": round(s_cnt * 0.5, 1),
                "nap_hours": round(n_cnt * 0.5, 1),
                "total_rest_hours": round((s_cnt + n_cnt) * 0.5, 1),
                "mask": mask
            })

        # Custom sleep debt vs user's target
        if days_with_sleep > 0:
            total_rest_h = (total_sleep_blocks + total_nap_blocks) * 0.5
            custom_debt = round((days_with_sleep * target_h) - total_rest_h, 1)
        else:
            custom_debt = 0.0

        return {
            "days_analyzed": days,
            "start_date": start_str,
            "end_date": end_str,
            "target_sleep_hours": target_h,
            "sri_score": ext.get("sri_score", 0.0),
            "sri_status": ext.get("sri_status", "Insufficient Data"),
            "avg_sleep_hours": chrono.get("avg_sleep_hours", 0.0),
            "last_7_days_avg_sleep": chrono.get("last_7_days_avg_sleep", 0.0),
            "sleep_debt_hours": custom_debt,
            "weekday_sleep_midpoint": chrono.get("weekday_sleep_midpoint", "--:--"),
            "weekend_sleep_midpoint": chrono.get("weekend_sleep_midpoint", "--:--"),
            "social_jetlag_minutes": chrono.get("social_jetlag_minutes", 0),
            "social_jetlag_hours": chrono.get("social_jetlag_hours", 0.0),
            "chronotype": chrono.get("chronotype", "Insufficient Data"),
            "peak_focus_window": chrono.get("peak_focus_window", "N/A"),
            "total_nap_hours": round(total_nap_blocks * 0.5, 1),
            "nightly_timeline": list(reversed(nightly_timeline))
        }


Plugin = CircadianSleepPlugin
