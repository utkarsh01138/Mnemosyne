"""
Universal Timetable & Calendar Ingestion Plugin for Project Mnemosyne.
Parses RFC 5545 .ics iCalendar feeds and files into the 48-block weekly timetable template.
Cross-platform: Windows, macOS, Linux (zero non-standard external dependencies).
"""
import os
import re
import json
import urllib.request
import datetime
import logging
from typing import Dict, Any, List, Optional, Tuple
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from plugins.base import BasePlugin

logger = logging.getLogger("mnemosyne.plugins.timetable_sync")

DAYS_MAP = {
    "MO": "Monday",
    "TU": "Tuesday",
    "WE": "Wednesday",
    "TH": "Thursday",
    "FR": "Friday",
    "SA": "Saturday",
    "SU": "Sunday"
}

DAY_INDEX_MAP = {
    0: "Monday",
    1: "Tuesday",
    2: "Wednesday",
    3: "Thursday",
    4: "Friday",
    5: "Saturday",
    6: "Sunday"
}


def unfold_ics_lines(raw_text: str) -> List[str]:
    """Unfold RFC 5545 folded lines (lines starting with space or tab continue the prior line)."""
    lines: List[str] = []
    for line in raw_text.splitlines():
        if line.startswith(" ") or line.startswith("\t"):
            if lines:
                lines[-1] += line[1:]
        else:
            lines.append(line)
    return lines


def parse_ics_datetime(val_str: str) -> Optional[Tuple[int, int, Optional[int]]]:
    """
    Extract (hour, minute, weekday_idx_or_None) from DTSTART/DTEND string.
    Example formats:
      20261124T093000Z
      20261124T093000
      T093000
    """
    m = re.search(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})", val_str)
    if m:
        year, month, day, hour, minute = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
        try:
            weekday = datetime.date(year, month, day).weekday()
        except Exception:
            weekday = None
        return hour, minute, weekday

    # Fallback: Time only format
    m_time = re.search(r"T?(\d{2})(\d{2})", val_str)
    if m_time:
        hour, minute = int(m_time.group(1)), int(m_time.group(2))
        return hour, minute, None

    return None


def calculate_block_range(start_h: int, start_m: int, end_h: int, end_m: int) -> Tuple[int, int]:
    """
    Map start/end hour and minute into Mnemosyne's 48-block indices (0 to 47).
    Each block covers a 30-minute interval.
    """
    start_block = start_h * 2 + (1 if start_m >= 30 else 0)

    total_end_minutes = end_h * 60 + end_m
    total_start_minutes = start_h * 60 + start_m
    if total_end_minutes <= total_start_minutes:
        # Default minimum 1 block (30 mins) if duration is 0 or negative
        total_end_minutes = total_start_minutes + 30

    end_block = max(start_block, (total_end_minutes - 1) // 30)

    # Clamp to [0, 47]
    start_block = max(0, min(47, start_block))
    end_block = max(start_block, min(47, end_block))
    return start_block, end_block


def parse_icalendar(ics_text: str, default_tag: str = "#study") -> Dict[str, List[Dict[str, Any]]]:
    """
    Parse VEVENT records from .ics content into recurring weekly template items.
    Returns dictionary mapping 'Monday'..'Sunday' to lists of block entries.
    """
    weekly_schedule: Dict[str, List[Dict[str, Any]]] = {
        "Monday": [], "Tuesday": [], "Wednesday": [], "Thursday": [],
        "Friday": [], "Saturday": [], "Sunday": []
    }

    lines = unfold_ics_lines(ics_text)
    in_event = False
    current_props: Dict[str, str] = {}

    for line in lines:
        line_clean = line.strip()
        if line_clean == "BEGIN:VEVENT":
            in_event = True
            current_props = {}
            continue
        elif line_clean == "END:VEVENT":
            if in_event and current_props:
                _process_vevent(current_props, weekly_schedule, default_tag)
            in_event = False
            current_props = {}
            continue

        if in_event and ":" in line_clean:
            prop_header, prop_value = line_clean.split(":", 1)
            # Property name can contain params, e.g. DTSTART;TZID=Asia/Kolkata
            prop_name = prop_header.split(";")[0].upper().strip()
            current_props[prop_name] = prop_value.strip()

    # Sort each day's blocks by start_block
    for day in weekly_schedule:
        weekly_schedule[day].sort(key=lambda x: x["start_block"])

    return weekly_schedule


def _process_vevent(props: Dict[str, str], schedule: Dict[str, List[Dict[str, Any]]], default_tag: str):
    summary = props.get("SUMMARY", "Event").replace("\\,", ",").replace("\\;", ";").strip()
    location = props.get("LOCATION", "").replace("\\,", ",").replace("\\;", ";").strip()
    dtstart_str = props.get("DTSTART", "")
    dtend_str = props.get("DTEND", "")
    rrule_str = props.get("RRULE", "")

    if not dtstart_str:
        return

    start_parsed = parse_ics_datetime(dtstart_str)
    if not start_parsed:
        return
    start_h, start_m, start_weekday = start_parsed

    if dtend_str:
        end_parsed = parse_ics_datetime(dtend_str)
        if end_parsed:
            end_h, end_m, _ = end_parsed
        else:
            end_h, end_m = start_h + 1, start_m
    else:
        end_h, end_m = start_h + 1, start_m

    start_block, end_block = calculate_block_range(start_h, start_m, end_h, end_m)

    # Build entry text
    entry_parts = [summary]
    if location:
        entry_parts.append(f"@{location}")
    if default_tag:
        tag_clean = default_tag if default_tag.startswith("#") else f"#{default_tag}"
        if tag_clean.lower() not in summary.lower():
            entry_parts.append(tag_clean)

    entry_text = " ".join(entry_parts)
    slot_obj = {
        "start_block": start_block,
        "end_block": end_block,
        "entry": entry_text
    }

    # Determine which days of the week this event applies to
    target_days: List[str] = []

    if rrule_str:
        # Check BYDAY parameter in RRULE
        byday_match = re.search(r"BYDAY=([A-Z,]+)", rrule_str)
        if byday_match:
            days_tokens = byday_match.group(1).split(",")
            for d in days_tokens:
                d_code = d[-2:]  # handle e.g. 1MO, 2TU or just MO
                if d_code in DAYS_MAP:
                    target_days.append(DAYS_MAP[d_code])

    if not target_days and start_weekday is not None:
        target_days.append(DAY_INDEX_MAP[start_weekday])

    for day in target_days:
        if day in schedule:
            schedule[day].append(dict(slot_obj))


class TimetableSyncRequest(BaseModel):
    ics_url: Optional[str] = None
    ics_file_path: Optional[str] = None
    default_tag: Optional[str] = None
    sync_mode: Optional[str] = "merge"


class TimetableUploadRequest(BaseModel):
    ics_content: str
    default_tag: Optional[str] = None
    sync_mode: Optional[str] = "merge"


class TimetableSyncPlugin(BasePlugin):
    id = "timetable_sync"
    name = "Timetable & Calendar Sync"
    version = "1.0.0"
    description = "Ingests university and work schedules from standard .ics iCalendar feeds or files into Mnemosyne's 48-block recurring timetable template."
    author = "Utkarsh"
    default_enabled = True
    configurable = True

    def __init__(self, manifest: Optional[Dict[str, Any]] = None):
        super().__init__(manifest)
        self.config: Dict[str, Any] = {}
        self.data_dir: str = ""
        self.timetable_file: str = ""

    def register(self, app: FastAPI, data_engine: Any, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> None:
        self.config = plugin_config or {}
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.data_dir = os.path.join(base_dir, "data")
        self.timetable_file = os.path.join(self.data_dir, "timetable_template.json")

        plugin = self

        @app.post("/api/plugins/timetable/sync")
        async def sync_timetable_endpoint(payload: Optional[TimetableSyncRequest] = None):
            return await plugin.handle_sync(payload)

        @app.post("/api/plugins/timetable/preview")
        async def preview_timetable_endpoint(payload: Optional[TimetableSyncRequest] = None):
            return await plugin.handle_preview(payload)

        @app.post("/api/plugins/timetable/upload")
        async def upload_timetable_endpoint(payload: TimetableUploadRequest):
            return await plugin.handle_upload(payload)

        logger.info("[TimetableSync] Registered endpoints (/api/plugins/timetable/*)")

    def on_settings_update(self, new_config: Dict[str, Any]) -> None:
        self.config.update(new_config)
        logger.info(f"[TimetableSync] Updated settings in memory: {new_config}")

    def _resolve_params(self, payload: Optional[TimetableSyncRequest] = None) -> Tuple[str, str, str, str]:
        ics_url = (payload.ics_url if payload and payload.ics_url else self.config.get("ics_url", "")).strip()
        ics_path = (payload.ics_file_path if payload and payload.ics_file_path else self.config.get("ics_file_path", "")).strip()
        default_tag = (payload.default_tag if payload and payload.default_tag else self.config.get("default_tag", "#study")).strip()
        sync_mode = (payload.sync_mode if payload and payload.sync_mode else self.config.get("sync_mode", "merge")).strip().lower()
        return ics_url, ics_path, default_tag, sync_mode

    def _load_ics_content(self, ics_url: str, ics_path: str) -> str:
        if ics_url:
            req = urllib.request.Request(
                ics_url,
                headers={"User-Agent": "Mnemosyne/2.4 (TimetableSyncPlugin; cross-platform)"}
            )
            with urllib.request.urlopen(req, timeout=12) as response:
                raw_bytes = response.read()
                return raw_bytes.decode("utf-8", errors="replace")

        if ics_path:
            norm_path = os.path.expanduser(ics_path)
            if not os.path.isabs(norm_path):
                norm_path = os.path.abspath(norm_path)
            if not os.path.isfile(norm_path):
                raise FileNotFoundError(f"Local calendar file not found: {norm_path}")
            with open(norm_path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()

        raise ValueError("Neither ics_url nor ics_file_path was specified.")

    def _apply_schedule_to_template(self, parsed_schedule: Dict[str, List[Dict[str, Any]]], sync_mode: str) -> Dict[str, Any]:
        existing: Dict[str, list] = {
            "Monday": [], "Tuesday": [], "Wednesday": [], "Thursday": [],
            "Friday": [], "Saturday": [], "Sunday": []
        }
        if os.path.isfile(self.timetable_file):
            try:
                with open(self.timetable_file, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        existing.update(data)
            except Exception as e:
                logger.warning(f"Error reading existing timetable: {e}")

        total_imported = 0
        counts_by_day = {}

        for day, new_slots in parsed_schedule.items():
            if sync_mode == "replace":
                existing[day] = new_slots
                total_imported += len(new_slots)
                counts_by_day[day] = len(new_slots)
            else:
                # Merge: avoid identical block duplicates
                day_slots = existing.get(day, [])
                for slot in new_slots:
                    # Check if already present
                    already = any(
                        s.get("start_block") == slot["start_block"] and
                        s.get("end_block") == slot["end_block"] and
                        s.get("entry", "").strip() == slot["entry"].strip()
                        for s in day_slots
                    )
                    if not already:
                        day_slots.append(slot)
                        total_imported += 1
                day_slots.sort(key=lambda x: x["start_block"])
                existing[day] = day_slots
                counts_by_day[day] = len(day_slots)

        # Atomic file write
        os.makedirs(os.path.dirname(self.timetable_file), exist_ok=True)
        tmp = self.timetable_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.timetable_file)

        return {
            "success": True,
            "sync_mode": sync_mode,
            "total_imported": total_imported,
            "counts_by_day": counts_by_day,
            "template": existing
        }

    async def handle_sync(self, payload: Optional[TimetableSyncRequest] = None) -> Dict[str, Any]:
        ics_url, ics_path, default_tag, sync_mode = self._resolve_params(payload)
        try:
            ics_content = self._load_ics_content(ics_url, ics_path)
            parsed = parse_icalendar(ics_content, default_tag=default_tag)
            return self._apply_schedule_to_template(parsed, sync_mode)
        except Exception as e:
            logger.error(f"[TimetableSync] Sync failed: {e}")
            raise HTTPException(status_code=400, detail=str(e))

    async def handle_preview(self, payload: Optional[TimetableSyncRequest] = None) -> Dict[str, Any]:
        ics_url, ics_path, default_tag, sync_mode = self._resolve_params(payload)
        try:
            ics_content = self._load_ics_content(ics_url, ics_path)
            parsed = parse_icalendar(ics_content, default_tag=default_tag)
            total_slots = sum(len(slots) for slots in parsed.values())
            return {
                "success": True,
                "total_events": total_slots,
                "schedule": parsed
            }
        except Exception as e:
            logger.error(f"[TimetableSync] Preview failed: {e}")
            raise HTTPException(status_code=400, detail=str(e))

    async def handle_upload(self, payload: TimetableUploadRequest) -> Dict[str, Any]:
        if not payload.ics_content or not payload.ics_content.strip():
            raise HTTPException(status_code=400, detail="Empty iCalendar (.ics) content received.")
        default_tag = (payload.default_tag or self.config.get("default_tag", "#study")).strip()
        sync_mode = (payload.sync_mode or self.config.get("sync_mode", "merge")).strip().lower()
        try:
            parsed = parse_icalendar(payload.ics_content, default_tag=default_tag)
            return self._apply_schedule_to_template(parsed, sync_mode)
        except Exception as e:
            logger.error(f"[TimetableSync] Upload ingestion failed: {e}")
            raise HTTPException(status_code=400, detail=str(e))


Plugin = TimetableSyncPlugin
