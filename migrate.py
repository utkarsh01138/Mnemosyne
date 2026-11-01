"""
Project Mnemosyne v2 - Legacy Data Migration Script
Melt wide-format Google Sheets export (48 time block columns)
into the flat 6-column schema:
    date, block_index, time_label, entry, primary_category_code, all_tags_array
"""

import csv
import datetime
import os
import re
from typing import Dict, List, Optional, Tuple

TAG_REGEX = re.compile(r'#([a-zA-Z0-9_&]+)')

TAG_TO_CATEGORY: Dict[str, int] = {
    # 0: Sleep (e.g., sleep, asleep, nap)
    'sleep': 0, 'asleep': 0, 'nap': 0,
    # 1: Study (e.g., math, phy, cs, study)
    'math': 1, 'phy': 1, 'physics': 1, 'cs': 1, 'study': 1, 'chem': 1, 'chemistry': 1,
    'eng': 1, 'english': 1, 'notes': 1, 'pyp': 1, 'pyq': 1, 'ece': 1, 'evs': 1,
    'quiz': 1, 'interview': 1, 'duolingo': 1, 'astro': 1,
    # 2: School (e.g., college, exams, snu)
    'college': 2, 'exams': 2, 'exam': 2, 'snu': 2, 'uni': 2, 'practicals': 2,
    'pace': 2, 'orientation': 2, 'seminar': 2, 'soe': 2,
    # 3: Projects (e.g., coding, mnemosyne, write)
    'coding': 3, 'mnemosyne': 3, 'write': 3, 'project': 3, 'projects': 3, 'ai': 3,
    'portfolio': 3, 'celestia': 3, 'aletheia': 3, 'prometheus': 3, 'strategen': 3,
    'prigma': 3, 'athena': 3, 'inps': 3, 'ouranos': 3, 'jwevo': 3, 'gdg': 3, 'mythia': 3,
    # 4: Exercise (e.g., gym, run, cardio)
    'gym': 4, 'run': 4, 'cardio': 4, 'walk': 4, 'walking': 4, 'swim': 4,
    'elliptical': 4, 'exercise': 4, 'football': 4, 'cycle': 4, 'treadmill': 4, 'dance': 4,
    # 5: Social (e.g., friends, family, party)
    'friends': 5, 'family': 5, 'party': 5, 'social': 5, '603': 5, 'clubsoc': 5,
    'call': 5, 'physoc': 5, 'mathsoc': 5, 'fest': 5, 'club': 5, 'scolding': 5,
    # 6: Rest & Recuperation (e.g., yt, movie, r&r, games)
    'yt': 6, 'movie': 6, 'movies': 6, 'r&r': 6, 'games': 6, 'tv': 6, 'insta': 6,
    'godofwar': 6, 'odyssey': 6, 'minecraft': 6, 'subnautica': 6, 'theater': 6,
    'theatre': 6, 'crying': 6, 'smogon': 6, 'spiderman': 6, 'chess': 6, 'nytpuzzles': 6, 'lego': 6,
    # 7: Chores (e.g., cleaning, admin, shower, packing)
    'cleaning': 7, 'admin': 7, 'shower': 7, 'packing': 7, 'morning': 7, 'setup': 7,
    'ablutions': 7, 'shopping': 7, 'chores': 7, 'organizing': 7, 'evening': 7,
    'journal': 7, 'night': 7, 'dressing': 7, 'cards': 7, 'cooking': 7, 'dailies': 7,
    'diy': 7, 'bake': 7, 'baking': 7, 'decorating': 7, 'drawing': 7, 'mail': 7,
    # 8: Travel (e.g., metro, train, flight, travel)
    'metro': 8, 'train': 8, 'flight': 8, 'travel': 8, 'auto': 8, 'audi': 8,
    'trip': 8, 'argo': 8, 'uber': 8, 'obi': 8, 'cab': 8, 'airport': 8, 'car': 8,
    # 9: Miscellaneous (e.g., meal, lunch, waiting, misc)
    'meal': 9, 'lunch': 9, 'waiting': 9, 'misc': 9, 'dinner': 9, 'brekkie': 9,
    'snacks': 9, 'coffee': 9, 'snack': 9, 'desert': 9
}

def parse_entry_tags(entry: str) -> Tuple[int, str]:
    """
    Extract tags using regex r'#([a-zA-Z0-9_&]+)' case-insensitively.
    Returns (primary_category_code, semicolon_delimited_tags_string).
    """
    if not entry or not entry.strip():
        return -1, ""
    
    tags = [m.lower() for m in TAG_REGEX.findall(entry)]
    if not tags:
        return -1, ""
    
    first_tag = tags[0]
    primary_code = TAG_TO_CATEGORY.get(first_tag, -1)
    all_tags_str = ";".join(tags)
    return primary_code, all_tags_str

def parse_legacy_date(date_str: str, default_year: int = 2026) -> str:
    """
    Converts dates like '25 Jan ' to '2026-01-25'.
    """
    cleaned = date_str.strip()
    dt = datetime.datetime.strptime(f"{cleaned} {default_year}", "%d %b %Y")
    return dt.strftime("%Y-%m-%d")

def migrate_csv(input_path: str, output_path: str) -> int:
    """
    Reads input wide CSV and writes out the flat schema CSV.
    Returns total rows written.
    """
    rows_written = 0
    with open(input_path, mode="r", encoding="utf-8", errors="replace") as fin:
        reader = csv.reader(fin)
        header = next(reader)
        # Verify header structure: Date, Day, 48 block columns
        time_labels = header[2:]
        if len(time_labels) != 48:
            raise ValueError(f"Expected 48 time block columns, found {len(time_labels)}")

        output_rows: List[List[object]] = []
        for row in reader:
            if not row or not row[0].strip():
                continue
            date_iso = parse_legacy_date(row[0])
            for block_idx, time_label in enumerate(time_labels):
                col_idx = 2 + block_idx
                raw_cell = row[col_idx].strip() if col_idx < len(row) else ""
                code, tags_str = parse_entry_tags(raw_cell)
                output_rows.append([
                    date_iso,
                    block_idx,
                    time_label,
                    raw_cell,
                    code,
                    tags_str
                ])

    with open(output_path, mode="w", newline="", encoding="utf-8") as fout:
        writer = csv.writer(fout, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
        writer.writerow(["date", "block_index", "time_label", "entry", "primary_category_code", "all_tags_array"])
        writer.writerows(output_rows)
        rows_written = len(output_rows)

    return rows_written

if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    input_file = os.path.join(current_dir, "Mnemosyne Migration - Log.csv")
    output_file = os.path.join(current_dir, "time_logs.csv")
    print(f"Migrating {input_file} -> {output_file}...")
    total = migrate_csv(input_file, output_file)
    print(f"Migration complete: {total} records written.")

