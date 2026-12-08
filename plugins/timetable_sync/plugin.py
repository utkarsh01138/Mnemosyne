"""
Timetable & Routine Plugin for Project Mnemosyne.

Provides:
- Recurring weekly timetable events (sleep, meals, classes, routines) with overnight support
- Habit / routine auto-detection from historical time logs
- Punishment / suppression when a user rewrites or dismisses an auto-generated suggestion
- Always-overwritable ghost suggestions on empty daily grid blocks
- Optional RFC 5545 .ics calendar import into recurring events
"""
import os
import re
import json
import uuid
import urllib.request
import datetime
import logging
from typing import Dict, Any, List, Optional, Tuple
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from plugins.base import BasePlugin

logger = logging.getLogger("mnemosyne.plugins.timetable_sync")

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def block_to_time_str(block_index: int) -> str:
    """Convert 0..47 block index to HH:MM (or 24:00 for 48)."""
    if block_index == 48:
        return "24:00"
    b = max(0, min(47, int(block_index)))
    total_mins = b * 30
    return f"{total_mins // 60:02d}:{total_mins % 60:02d}"


def expand_event_blocks_for_weekday(event: Dict[str, Any], weekday: str) -> List[int]:
    """
    Return all 0..47 block indices covered by an event on a given weekday.
    Supports overnight events where end_block <= start_block (e.g. 23:00 -> 07:00).
    """
    days = event.get("days") or []
    start_b = int(event.get("start_block", 0))
    end_b = int(event.get("end_block", 0))
    if not (0 <= start_b <= 47) or not (0 <= end_b <= 48):
        return []

    day_idx = WEEKDAYS.index(weekday) if weekday in WEEKDAYS else -1
    if day_idx < 0:
        return []
    prev_weekday = WEEKDAYS[(day_idx - 1) % 7]

    blocks: List[int] = []
    if start_b < end_b:
        if weekday in days:
            blocks.extend(range(start_b, end_b))
    elif start_b > end_b:
        # Overnight wrap: start_b..47 on scheduled day, 0..end_b-1 on the next day
        if weekday in days:
            blocks.extend(range(start_b, 48))
        if prev_weekday in days and end_b > 0:
            blocks.extend(range(0, end_b))
    else:
        # Single-block fallback if start == end
        if weekday in days:
            blocks.append(start_b)
    return blocks


def _unfold_ics_lines(raw_text: str) -> List[str]:
    raw_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    unfolded: List[str] = []
    for line in raw_text.split("\n"):
        if line.startswith((" ", "\t")) and unfolded:
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line)
    return unfolded


def _parse_ics_datetime(dt_str: str) -> Optional[datetime.datetime]:
    if not dt_str:
        return None
    clean = dt_str.strip().rstrip("Z")
    m = re.match(r"^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})?", clean)
    if m:
        return datetime.datetime(
            int(m.group(1)), int(m.group(2)), int(m.group(3)),
            int(m.group(4)), int(m.group(5)), int(m.group(6) or 0)
        )
    return None


def parse_ics_to_events(ics_text: str, default_tag: str = "#study") -> List[Dict[str, Any]]:
    """Parse RFC 5545 .ics text into TimetableSyncPlugin event objects."""
    lines = _unfold_ics_lines(ics_text)
    raw_events: List[Dict[str, str]] = []
    in_event = False
    cur: Dict[str, str] = {}

    for line in lines:
        s = line.strip()
        if s == "BEGIN:VEVENT":
            in_event = True
            cur = {}
        elif s == "END:VEVENT":
            if in_event:
                raw_events.append(cur)
            in_event = False
            cur = {}
        elif in_event and ":" in line:
            key_part, val = line.split(":", 1)
            prop = key_part.split(";")[0].upper().strip()
            cur[prop] = val.strip()

    ics_day_map = {
        "MO": "Monday", "TU": "Tuesday", "WE": "Wednesday", "TH": "Thursday",
        "FR": "Friday", "SA": "Saturday", "SU": "Sunday"
    }
    tag_suffix = f" {default_tag.strip()}" if default_tag and default_tag.strip() else ""
    if tag_suffix and not default_tag.strip().startswith("#"):
        tag_suffix = f" #{default_tag.strip()}"

    grouped: Dict[Tuple[str, int, int], set] = {}
    for ev in raw_events:
        summary = ev.get("SUMMARY", "").strip()
        if not summary:
            continue
        dt_start = _parse_ics_datetime(ev.get("DTSTART", ""))
        dt_end = _parse_ics_datetime(ev.get("DTEND", ""))
        if not dt_start:
            continue
        if not dt_end or dt_end <= dt_start:
            dt_end = dt_start + datetime.timedelta(minutes=30)

        start_b = (dt_start.hour * 60 + dt_start.minute) // 30
        end_mins = dt_end.hour * 60 + dt_end.minute
        end_b = (end_mins + 29) // 30
        if end_b <= start_b:
            end_b = start_b + 1
        end_b = min(48, end_b)

        days = set()
        rrule = ev.get("RRULE", "")
        if "BYDAY=" in rrule:
            m = re.search(r"BYDAY=([A-Z,]+)", rrule)
            if m:
                for code in m.group(1).split(","):
                    if code in ics_day_map:
                        days.add(ics_day_map[code])
        if not days:
            days.add(WEEKDAYS[dt_start.weekday()])

        title = summary if "#" in summary else f"{summary}{tag_suffix}".strip()
        key = (title, start_b, end_b)
        grouped.setdefault(key, set()).update(days)

    result: List[Dict[str, Any]] = []
    for (title, start_b, end_b), days_set in grouped.items():
        ordered_days = [d for d in WEEKDAYS if d in days_set]
        result.append({
            "id": f"evt_{uuid.uuid4().hex[:10]}",
            "title": title,
            "days": ordered_days,
            "start_block": start_b,
            "end_block": end_b,
            "source": "ics",
        })
    return result


# --- Pydantic Models ---
class EventPayload(BaseModel):
    id: Optional[str] = None
    title: str = Field(..., min_length=1, max_length=200)
    days: List[str] = Field(..., min_length=1)
    start_block: int = Field(..., ge=0, le=47)
    end_block: int = Field(..., ge=0, le=48)
    source: str = "manual"


class PromoteSuggestionPayload(BaseModel):
    weekday: str
    block_index: int = Field(..., ge=0, le=47)
    entry: str


class PunishSuggestionPayload(BaseModel):
    weekday: str
    block_index: int = Field(..., ge=0, le=47)
    entry: str


class RestorePunishmentPayload(BaseModel):
    key: str


class IcsImportPayload(BaseModel):
    ics_url: Optional[str] = None
    ics_file_path: Optional[str] = None
    ics_content: Optional[str] = None
    default_tag: Optional[str] = None
    replace_ics: bool = True


class TimetableSyncPlugin(BasePlugin):
    id = "timetable_sync"
    name = "Timetable & Routine"
    version = "2.0.0"
    description = (
        "Recurring weekly timetable for sleep, meals, classes, and routines. "
        "Auto-learns consistent habits from logs and suppresses suggestions if rewritten."
    )

    def __init__(self, manifest: Optional[Dict[str, Any]] = None):
        super().__init__(manifest)
        self.app: Optional[FastAPI] = None
        self.data_engine: Any = None
        self.config: Dict[str, Any] = {}
        self.data_dir: str = ""
        self.state_file: str = ""

    def register(self, app: FastAPI, data_engine: Any, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> None:
        self.app = app
        self.data_engine = data_engine
        self.config = plugin_config or {}
        self.data_dir = os.path.dirname(os.path.abspath(data_engine.csv_path))
        self.state_file = os.path.join(self.data_dir, "timetable_state.json")
        self._ensure_state_initialized()

        @app.get("/api/plugins/timetable_sync/state")
        def get_state_endpoint(date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")):
            ref_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
            return self.get_full_state(ref_date)

        @app.post("/api/plugins/timetable_sync/events")
        def upsert_event_endpoint(payload: EventPayload):
            return self.upsert_event(payload)

        @app.delete("/api/plugins/timetable_sync/events/{event_id}")
        def delete_event_endpoint(event_id: str):
            return self.delete_event(event_id)

        @app.get("/api/plugins/timetable_sync/suggestions")
        def get_suggestions_endpoint(date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")):
            target_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
            return self.get_suggestions_for_date(target_date)

        @app.post("/api/plugins/timetable_sync/suggestions/promote")
        def promote_suggestion_endpoint(payload: PromoteSuggestionPayload):
            return self.promote_suggestion(payload)

        @app.post("/api/plugins/timetable_sync/suggestions/punish")
        def punish_suggestion_endpoint(payload: PunishSuggestionPayload):
            return self.punish_suggestion(payload.weekday, payload.block_index, payload.entry)

        @app.post("/api/plugins/timetable_sync/punishments/restore")
        def restore_punishment_endpoint(payload: RestorePunishmentPayload):
            return self.restore_punishment(payload.key)

        @app.post("/api/plugins/timetable_sync/ics/import")
        def import_ics_endpoint(payload: IcsImportPayload):
            return self.import_ics(payload)

        logger.info("[TimetableSync] Registered v2.0 Timetable & Routine endpoints")

    # --- Persistence ---
    def _ensure_state_initialized(self) -> None:
        if os.path.isfile(self.state_file):
            return
        state: Dict[str, Any] = {"events": [], "punishments": {}}

        # One-time migration from legacy timetable_template.json if present
        legacy_file = os.path.join(self.data_dir, "timetable_template.json")
        if os.path.isfile(legacy_file):
            try:
                with open(legacy_file, "r", encoding="utf-8-sig") as f:
                    legacy = json.load(f)
                if isinstance(legacy, dict):
                    state["events"] = self._convert_legacy_template(legacy)
            except Exception as e:
                logger.warning(f"[TimetableSync] Legacy migration skipped: {e}")

        self._save_state(state)

    def _convert_legacy_template(self, legacy: Dict[str, list]) -> List[Dict[str, Any]]:
        grouped: Dict[Tuple[str, int, int], List[str]] = {}
        for day in WEEKDAYS:
            for slot in legacy.get(day, []) or []:
                entry = str(slot.get("entry", "")).strip()
                if not entry:
                    continue
                sb = int(slot.get("start_block", 0))
                eb = int(slot.get("end_block", sb + 1))
                grouped.setdefault((entry, sb, eb), []).append(day)

        events: List[Dict[str, Any]] = []
        for (title, sb, eb), days in grouped.items():
            events.append({
                "id": f"evt_{uuid.uuid4().hex[:10]}",
                "title": title,
                "days": days,
                "start_block": sb,
                "end_block": eb,
                "source": "manual",
            })
        return events

    def _load_state(self) -> Dict[str, Any]:
        if os.path.isfile(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    data.setdefault("events", [])
                    data.setdefault("punishments", {})
                    return data
            except Exception as e:
                logger.warning(f"[TimetableSync] Could not read state: {e}")
        return {"events": [], "punishments": {}}

    def _save_state(self, state: Dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        tmp = self.state_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.state_file)

    # --- Settings Helpers ---
    def _auto_suggest_enabled(self) -> bool:
        val = self.config.get("auto_suggest_enabled", True)
        if isinstance(val, str):
            return val.strip().lower() not in ("false", "0", "no", "off")
        return bool(val)

    def _lookback_weeks(self) -> int:
        try:
            return max(2, min(52, int(self.config.get("lookback_weeks", 6))))
        except (TypeError, ValueError):
            return 6

    def _min_occurrences(self) -> int:
        try:
            return max(2, min(20, int(self.config.get("min_occurrences", 3))))
        except (TypeError, ValueError):
            return 3

    # --- Explicit Events ---
    def _explicit_block_map_for_weekday(self, events: List[Dict[str, Any]], weekday: str) -> Dict[int, Dict[str, Any]]:
        """Map block_index -> explicit event info for a given weekday."""
        block_map: Dict[int, Dict[str, Any]] = {}
        for evt in events:
            for b in expand_event_blocks_for_weekday(evt, weekday):
                block_map[b] = {
                    "entry": evt["title"],
                    "source": evt.get("source", "manual"),
                    "event_id": evt["id"],
                }
        return block_map

    def upsert_event(self, payload: EventPayload) -> Dict[str, Any]:
        valid_days = [d for d in WEEKDAYS if d in payload.days]
        if not valid_days:
            raise HTTPException(status_code=400, detail="Select at least one valid weekday.")
        title = payload.title.strip()
        if not title:
            raise HTTPException(status_code=400, detail="Event title cannot be empty.")

        state = self._load_state()
        events = state["events"]

        if payload.id:
            for evt in events:
                if evt["id"] == payload.id:
                    evt["title"] = title
                    evt["days"] = valid_days
                    evt["start_block"] = payload.start_block
                    evt["end_block"] = payload.end_block
                    evt["source"] = payload.source or evt.get("source", "manual")
                    self._save_state(state)
                    return {"success": True, "event": evt}

        new_evt = {
            "id": f"evt_{uuid.uuid4().hex[:10]}",
            "title": title,
            "days": valid_days,
            "start_block": payload.start_block,
            "end_block": payload.end_block,
            "source": payload.source or "manual",
        }
        events.append(new_evt)
        self._save_state(state)
        return {"success": True, "event": new_evt}

    def delete_event(self, event_id: str) -> Dict[str, Any]:
        state = self._load_state()
        before = len(state["events"])
        state["events"] = [e for e in state["events"] if e.get("id") != event_id]
        if len(state["events"]) == before:
            raise HTTPException(status_code=404, detail="Event not found.")
        self._save_state(state)
        return {"success": True, "deleted_id": event_id}

    # --- Habit Detection & Punishment Engine ---
    @staticmethod
    def _punishment_key(weekday: str, block_index: int, normalized_entry: str) -> str:
        return f"{weekday}:{block_index}:{normalized_entry.strip().lower()}"

    def _compute_auto_suggestions(
        self,
        ref_date: str,
        state: Dict[str, Any],
        target_weekday: Optional[str] = None,
    ) -> Dict[str, Dict[int, Dict[str, Any]]]:
        """
        Scan historical logs strictly before `ref_date` within `lookback_weeks`
        to detect consistent routines per (weekday, block_index).
        Returns { weekday: { block_index: suggestion_dict } }.
        """
        if not self._auto_suggest_enabled() or self.data_engine is None:
            return {}
        df = getattr(self.data_engine, "df", None)
        if df is None or df.empty:
            return {}

        try:
            ref_dt = datetime.date.fromisoformat(ref_date)
        except ValueError:
            ref_dt = datetime.date.today()

        lookback_days = self._lookback_weeks() * 7
        min_date_str = (ref_dt - datetime.timedelta(days=lookback_days)).isoformat()
        ref_date_str = ref_dt.isoformat()

        hist = df[(df["date"] >= min_date_str) & (df["date"] < ref_date_str)]
        if hist.empty:
            return {}

        min_occ = self._min_occurrences()
        punishments = state.get("punishments", {})
        events = state.get("events", [])
        explicit_by_day = {
            d: self._explicit_block_map_for_weekday(events, d)
            for d in ([target_weekday] if target_weekday else WEEKDAYS)
        }

        # Group entries by (weekday, block_index)
        slot_entries: Dict[Tuple[str, int], List[str]] = {}
        date_to_weekday: Dict[str, str] = {}
        for _, row in hist.iterrows():
            entry_raw = str(row["entry"]).strip() if row["entry"] is not None else ""
            if not entry_raw or entry_raw.lower() == "nan":
                continue
            d_str = str(row["date"])
            wd = date_to_weekday.get(d_str)
            if wd is None:
                try:
                    wd = WEEKDAYS[datetime.date.fromisoformat(d_str).weekday()]
                except ValueError:
                    continue
                date_to_weekday[d_str] = wd
            if target_weekday and wd != target_weekday:
                continue
            b_idx = int(row["block_index"])
            if b_idx in explicit_by_day.get(wd, {}):
                continue
            slot_entries.setdefault((wd, b_idx), []).append(entry_raw)

        result: Dict[str, Dict[int, Dict[str, Any]]] = {}
        for (wd, b_idx), entries in slot_entries.items():
            total = len(entries)
            if total < min_occ:
                continue

            # Count case-insensitively, keeping the most recent casing
            counts: Dict[str, int] = {}
            display_form: Dict[str, str] = {}
            for e in entries:
                norm = e.lower()
                counts[norm] = counts.get(norm, 0) + 1
                display_form[norm] = e

            # Rank candidates by frequency
            ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
            for norm, cnt in ranked:
                if cnt < min_occ:
                    break
                if (cnt / total) < 0.45:
                    continue
                pkey = self._punishment_key(wd, b_idx, norm)
                p_rec = punishments.get(pkey)
                if p_rec and p_rec.get("suppressed", False):
                    # Punished suggestion: never suggest it again unless restored
                    continue

                result.setdefault(wd, {})[b_idx] = {
                    "weekday": wd,
                    "block_index": b_idx,
                    "time_label": block_to_time_str(b_idx),
                    "entry": display_form[norm],
                    "normalized": norm,
                    "source": "auto",
                    "occurrences": cnt,
                    "sample_size": total,
                    "confidence": round(cnt / total, 2),
                }
                break

        return result

    def get_suggestions_for_date(self, date_str: str) -> Dict[str, Any]:
        try:
            dt = datetime.date.fromisoformat(date_str)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format.")
        weekday = WEEKDAYS[dt.weekday()]
        state = self._load_state()
        explicit = self._explicit_block_map_for_weekday(state["events"], weekday)
        auto_map = self._compute_auto_suggestions(date_str, state, target_weekday=weekday).get(weekday, {})

        merged: Dict[str, Dict[str, Any]] = {}
        for b_idx, sug in auto_map.items():
            merged[str(b_idx)] = sug
        for b_idx, exp in explicit.items():
            merged[str(b_idx)] = exp

        return {
            "date": date_str,
            "weekday": weekday,
            "blocks": merged,
        }

    def get_full_state(self, ref_date: str) -> Dict[str, Any]:
        state = self._load_state()
        auto_by_day = self._compute_auto_suggestions(ref_date, state)
        auto_list: List[Dict[str, Any]] = []
        for wd in WEEKDAYS:
            for b_idx in sorted(auto_by_day.get(wd, {}).keys()):
                auto_list.append(auto_by_day[wd][b_idx])

        punishments_list = [
            {"key": k, **v}
            for k, v in state.get("punishments", {}).items()
            if v.get("suppressed", False)
        ]

        return {
            "events": state["events"],
            "auto_suggestions": auto_list,
            "punishments": punishments_list,
            "settings": {
                "auto_suggest_enabled": self._auto_suggest_enabled(),
                "lookback_weeks": self._lookback_weeks(),
                "min_occurrences": self._min_occurrences(),
            },
        }

    def promote_suggestion(self, payload: PromoteSuggestionPayload) -> Dict[str, Any]:
        if payload.weekday not in WEEKDAYS:
            raise HTTPException(status_code=400, detail="Invalid weekday.")
        evt_payload = EventPayload(
            title=payload.entry,
            days=[payload.weekday],
            start_block=payload.block_index,
            end_block=min(48, payload.block_index + 1),
            source="promoted",
        )
        return self.upsert_event(evt_payload)

    def punish_suggestion(self, weekday: str, block_index: int, entry: str) -> Dict[str, Any]:
        norm = entry.strip().lower()
        if not norm or weekday not in WEEKDAYS:
            raise HTTPException(status_code=400, detail="Invalid suggestion to punish.")
        state = self._load_state()
        pkey = self._punishment_key(weekday, block_index, norm)
        existing = state["punishments"].get(pkey, {})
        state["punishments"][pkey] = {
            "weekday": weekday,
            "block_index": block_index,
            "time_label": block_to_time_str(block_index),
            "entry": entry.strip(),
            "normalized": norm,
            "count": int(existing.get("count", 0)) + 1,
            "suppressed": True,
            "punished_at": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        self._save_state(state)
        logger.info(f"[TimetableSync] Punished & suppressed auto-suggestion '{entry}' at {weekday} block {block_index}")
        return {"success": True, "key": pkey}

    def restore_punishment(self, key: str) -> Dict[str, Any]:
        state = self._load_state()
        if key not in state["punishments"]:
            raise HTTPException(status_code=404, detail="Punishment record not found.")
        del state["punishments"][key]
        self._save_state(state)
        return {"success": True, "restored_key": key}

    def on_block_save(self, date_str: str, block_index: int, entry: str, category_code: int) -> None:
        """
        When a user writes a cell on their own, check if they rewrote an active
        auto-generated suggestion. If so, punish & suppress that suggestion.
        """
        new_clean = (entry or "").strip()
        if not new_clean:
            return
        try:
            dt = datetime.date.fromisoformat(date_str)
        except ValueError:
            return

        weekday = WEEKDAYS[dt.weekday()]
        state = self._load_state()
        explicit = self._explicit_block_map_for_weekday(state["events"], weekday)
        if block_index in explicit:
            # Explicit timetable events are always overwritable for the day without punishment
            return

        auto_map = self._compute_auto_suggestions(date_str, state, target_weekday=weekday).get(weekday, {})
        sug = auto_map.get(block_index)
        if not sug:
            return

        if new_clean.lower() != sug["normalized"]:
            pkey = self._punishment_key(weekday, block_index, sug["normalized"])
            existing = state["punishments"].get(pkey, {})
            state["punishments"][pkey] = {
                "weekday": weekday,
                "block_index": block_index,
                "time_label": block_to_time_str(block_index),
                "entry": sug["entry"],
                "normalized": sug["normalized"],
                "rewritten_with": new_clean,
                "count": int(existing.get("count", 0)) + 1,
                "suppressed": True,
                "punished_at": datetime.datetime.now().isoformat(timespec="seconds"),
            }
            self._save_state(state)
            logger.info(
                f"[TimetableSync] User rewrote auto-suggestion '{sug['entry']}' -> '{new_clean}' "
                f"at {weekday} block {block_index}; suppressed."
            )

    # --- Optional .ics Import ---
    def import_ics(self, payload: IcsImportPayload) -> Dict[str, Any]:
        ics_url = (payload.ics_url if payload.ics_url is not None else self.config.get("ics_url", "")).strip()
        ics_path = (payload.ics_file_path if payload.ics_file_path is not None else self.config.get("ics_file_path", "")).strip()
        default_tag = (payload.default_tag if payload.default_tag is not None else self.config.get("default_tag", "#study")).strip()

        raw_text = ""
        if payload.ics_content and payload.ics_content.strip():
            raw_text = payload.ics_content
        elif ics_url:
            try:
                req = urllib.request.Request(ics_url, headers={"User-Agent": "Mnemosyne/2.4 (TimetableSync)"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw_text = resp.read().decode("utf-8", errors="replace")
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Failed to fetch .ics URL: {e}")
        elif ics_path:
            expanded = os.path.expanduser(ics_path)
            if not os.path.isfile(expanded):
                raise HTTPException(status_code=400, detail=f"File not found: {expanded}")
            with open(expanded, "r", encoding="utf-8", errors="replace") as f:
                raw_text = f.read()
        else:
            raise HTTPException(status_code=400, detail="Provide an .ics URL, file path, or file upload.")

        imported = parse_ics_to_events(raw_text, default_tag=default_tag)
        state = self._load_state()
        if payload.replace_ics:
            state["events"] = [e for e in state["events"] if e.get("source") != "ics"]
        state["events"].extend(imported)
        self._save_state(state)
        return {"success": True, "imported_count": len(imported), "events": imported}


Plugin = TimetableSyncPlugin
