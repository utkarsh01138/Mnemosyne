"""
Obsidian Vault Sync Plugin for Project Mnemosyne.
Synchronizes daily 48-block timeline logs and habit checklists directly into Obsidian 07_Journals.
"""
import os
import re
import json
import datetime
import collections
from typing import Dict, Any, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


class ObsidianSyncRequest(BaseModel):
    date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")


CATEGORY_NAMES = {
    -2: "Unfilled",
    -1: "Unmatched",
     0: "Sleep",
     1: "Study",
     2: "School",
     3: "Projects",
     4: "Exercise",
     5: "Social",
     6: "Rest & Recuperation",
     7: "Chores",
     8: "Travel",
     9: "Miscellaneous"
}


def get_obsidian_journal_filename(dt: datetime.date) -> str:
    """Format filename matching user's Obsidian 07_Journals pattern: YYYY.MM.DD, Ddd, Mmmmm D[st|nd|rd|th].md."""
    day = dt.day
    if 11 <= (day % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{dt.strftime('%Y.%m.%d')}, {dt.strftime('%a')}, {dt.strftime('%B')} {day}{suffix}.md"


def load_headlines(data_dir: str) -> Dict[str, str]:
    headlines_file = os.path.join(data_dir, "headlines.json")
    if os.path.exists(headlines_file):
        try:
            with open(headlines_file, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}


def perform_sync(date_str: str, engine: Any, vault_dir: str, data_dir: str) -> dict:
    """Synchronize the specified date's log into Obsidian."""
    vault_dir = vault_dir.strip() if vault_dir else ""
    if not vault_dir or not os.path.isdir(vault_dir):
        return {
            "success": False,
            "disabled": True,
            "message": f"Obsidian vault directory '{vault_dir}' not found. Please verify the path in Settings (⚙️)."
        }

    try:
        dt = datetime.date.fromisoformat(date_str)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid date format, expected YYYY-MM-DD")

    journals_dir = os.path.join(vault_dir, "07_Journals")
    if not os.path.exists(journals_dir):
        os.makedirs(journals_dir, exist_ok=True)

    filename = get_obsidian_journal_filename(dt)
    target_path = os.path.join(journals_dir, filename)

    blocks = engine.get_blocks_for_date(date_str)
    filled_blocks = [b for b in blocks if b["entry"] and b["entry"].strip()]
    total_hours = len(filled_blocks) * 0.5
    coverage_pct = round((total_hours / 24.0) * 100, 1)

    cat_counts = collections.defaultdict(int)
    for b in filled_blocks:
        cat_counts[b["primary_category_code"]] += 1
    
    sleep_h = cat_counts.get(0, 0) * 0.5
    study_h = (cat_counts.get(1, 0) + cat_counts.get(2, 0)) * 0.5
    proj_h = cat_counts.get(3, 0) * 0.5
    exercise_h = cat_counts.get(4, 0) * 0.5

    tag_counts = collections.defaultdict(int)
    for b in filled_blocks:
        for t in b.get("all_tags", []):
            tag_counts[t] += 1
    
    custom_tags_path = os.path.join(data_dir, "tags_custom.json")
    priority_tags = {"projects", "coding", "study", "work", "math"}
    if os.path.isfile(custom_tags_path):
        try:
            with open(custom_tags_path, "r", encoding="utf-8-sig") as f:
                custom_map = json.load(f)
            if isinstance(custom_map, dict):
                for t_name, c_code in custom_map.items():
                    if c_code in (1, 2, 3):
                        priority_tags.add(str(t_name).lstrip("#").lower())
        except Exception:
            pass

    coursework_bullets = []
    seen_tags = set()
    for t in sorted(priority_tags):
        if t in tag_counts:
            coursework_bullets.append(f"- **#{t}**: {tag_counts[t] * 0.5:.1f}h")
            seen_tags.add(t)

    for t, cnt in sorted(tag_counts.items(), key=lambda x: -x[1]):
        if t not in seen_tags and cnt * 0.5 >= 1.0:
            coursework_bullets.append(f"- **#{t}**: {cnt * 0.5:.1f}h")

    headlines = load_headlines(data_dir)
    headline = headlines.get(date_str, "").strip()

    table_lines = ["| Time | Activity | Category |", "| :--- | :--- | :--- |"]
    for b in blocks:
        entry_txt = b["entry"].strip()
        if entry_txt:
            cat_name = CATEGORY_NAMES.get(b["primary_category_code"], "Other")
            table_lines.append(f"| {b['time_label']} | {entry_txt} | {cat_name} |")
        else:
            table_lines.append(f"| {b['time_label']} | *Unfilled* | — |")
    table_str = "\n".join(table_lines)

    course_str = "\n".join(coursework_bullets) if coursework_bullets else "- *No specific academic course tags logged today*"

    log_section = f"""### ⏳ Mnemosyne Log

> [!info] **Daily Overview — {date_str}**
> **Headline:** {headline if headline else "*No headline recorded*"}
> **Logged Time:** {total_hours:.1f}h / 24.0h ({coverage_pct}%) · **Sleep:** {sleep_h:.1f}h · **Study & Academics:** {study_h:.1f}h · **Projects:** {proj_h:.1f}h · **Exercise:** {exercise_h:.1f}h

#### 📚 Coursework & Focus Log
{course_str}

<details>
<summary><b>⏱️ View 48-Block Timeline Matrix ({total_hours:.1f}h logged)</b></summary>

{table_str}

</details>
"""

    created_new = False
    checked_habit = False

    if os.path.exists(target_path):
        with open(target_path, "r", encoding="utf-8") as f:
            content = f.read()

        if "- [ ] [[Project Mnemosyne|Mnemosyne]]" in content:
            content = content.replace("- [ ] [[Project Mnemosyne|Mnemosyne]]", "- [x] [[Project Mnemosyne|Mnemosyne]]")
            checked_habit = True
        elif "- [x] [[Project Mnemosyne|Mnemosyne]]" in content:
            checked_habit = True

        if "### ⏳ Mnemosyne Log" in content:
            content = re.sub(
                r'### ⏳ Mnemosyne Log.*?(?=\n### |\Z)',
                log_section.strip() + "\n\n",
                content,
                flags=re.DOTALL
            )
        else:
            insert_anchor = "### 🔗 Tags & Related Topics"
            if insert_anchor in content:
                content = content.replace(insert_anchor, log_section.strip() + "\n\n---\n\n" + insert_anchor)
            elif "### ✅ Vault Tasks" in content:
                content = content.replace("### ✅ Vault Tasks", log_section.strip() + "\n\n---\n\n### ✅ Vault Tasks")
            else:
                content = content.rstrip() + "\n\n---\n\n" + log_section.strip() + "\n"

        with open(target_path, "w", encoding="utf-8") as f:
            f.write(content)
    else:
        created_new = True
        checked_habit = True
        now_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        day = dt.day
        if 11 <= (day % 100) <= 13:
            sfx = "th"
        else:
            sfx = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
        title_str = f"{dt.strftime('%Y.%m.%d')}, {dt.strftime('%a')}, {dt.strftime('%B')} {day}{sfx}"
        full_content = f"""---
created: {now_ts}
modified: {now_ts}
---

# {title_str}

> [!quote] ## 📝 Journal
> 

---

### ⚡ To-do

- [ ] 

---

### 📅 Dailies

- [ ] Duolingo
- [x] [[Project Mnemosyne|Mnemosyne]]
- [ ] Obi Journal
- [ ] Exercise
- [ ] Touch Grass
- [ ] NYT Wordle
- [ ] NYT Mini

---

{log_section.strip()}

---

### 🔗 Tags & Related Topics

- [[Journal Template]]

---

### ✅ Vault Tasks

```tasks
not done
due on or before {date_str}
```
"""
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(full_content)

    return {
        "success": True,
        "created_new": created_new,
        "file_path": target_path,
        "file_name": filename,
        "checked_habit": checked_habit,
        "date": date_str,
        "total_hours": total_hours,
        "coverage_pct": coverage_pct
    }


def register(app: FastAPI, data_engine: Any, plugin_config: dict, global_config: dict):
    """Register Obsidian Sync routes with the FastAPI application."""
    data_dir = getattr(data_engine, "data_dir", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data"))

    @app.post("/api/export/obsidian")
    async def export_obsidian_endpoint(payload: ObsidianSyncRequest):
        # Resolve vault dir from plugin_config or global_config
        vault_dir = plugin_config.get("vault_dir") or global_config.get("obsidian_vault_dir", "")
        # Check enabled state
        obsidian_enabled = global_config.get("obsidian_sync_enabled", True)
        if not obsidian_enabled:
            return {
                "success": False,
                "disabled": True,
                "message": "Obsidian sync is currently disabled in Settings (⚙️)."
            }
        return perform_sync(payload.date, data_engine, vault_dir, data_dir)
