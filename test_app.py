"""
Test suite for Project Mnemosyne v2 API and Data Engine
"""

import os
import sys
import unittest
from fastapi.testclient import TestClient

# Ensure current dir is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from app import app, data_engine, parse_entry, TAG_TO_CATEGORY, CATEGORY_INFO

client = TestClient(app)

class TestMnemosyne(unittest.TestCase):
    def test_parse_entry_cases(self):
        # Case 0: empty string returns code -2 (unfilled)
        code, tags = parse_entry("")
        self.assertEqual(code, -2)
        self.assertEqual(tags, "")

        code, tags = parse_entry("   ")
        self.assertEqual(code, -2)
        self.assertEqual(tags, "")

        # Case 1: single tag
        code, tags = parse_entry("Learning C++ #cs")
        self.assertEqual(code, 1)
        self.assertEqual(tags, "cs")

        # Case 2: multiple tags
        code, tags = parse_entry("Coding and lunch with friends #cs #lunch #social")
        self.assertEqual(code, 1)
        self.assertEqual(tags, "cs;lunch;social")

        # Case 3: case insensitivity
        code, tags = parse_entry("Sleeping in #Asleep")
        self.assertEqual(code, 0)
        self.assertEqual(tags, "asleep")

        # Case 4: no hashtag (plain text)
        code, tags = parse_entry("Sleeping without tag")
        self.assertEqual(code, -1)
        self.assertEqual(tags, "")

        # Case 5: unknown tag
        code, tags = parse_entry("Exploring unknown #random123")
        self.assertEqual(code, -1)
        self.assertEqual(tags, "random123")

    def test_get_categories(self):
        res = client.get("/api/categories")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("categories", data)
        # Check all 10 categories + unmatched are present (-1 to 9)
        for i in range(-1, 10):
            self.assertIn(str(i), data["categories"])

    def test_get_blocks_migrated_day(self):
        res = client.get("/api/blocks?date=2026-01-25")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["date"], "2026-01-25")
        self.assertEqual(len(data["blocks"]), 48)
        
        # Block 0 on Jan 25 was #asleep
        block0 = data["blocks"][0]
        self.assertEqual(block0["block_index"], 0)
        self.assertEqual(block0["primary_category_code"], 0)
        self.assertEqual(block0["entry"], "#asleep")

    def test_upsert_blocks(self):
        test_date = "2026-11-02"
        payload = {
            "date": test_date,
            "updates": [
                {"block_index": 10, "entry": "Building Mnemosyne v2 #mnemosyne #projects"},
                {"block_index": 11, "entry": "Writing unit tests #cs"}
            ]
        }
        res = client.post("/api/blocks", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["updated_count"], 2)

        # Verify blocks are returned correctly
        blocks = data["blocks"]
        self.assertEqual(blocks[0]["primary_category_code"], 3)  # projects
        self.assertEqual(blocks[0]["all_tags"], ["mnemosyne", "projects"])
        self.assertEqual(blocks[1]["primary_category_code"], 1)  # study
        self.assertEqual(blocks[1]["all_tags"], ["cs"])

        # Fetch day again to confirm persistence
        get_res = client.get(f"/api/blocks?date={test_date}")
        self.assertEqual(get_res.status_code, 200)
        day_data = get_res.json()
        self.assertEqual(day_data["blocks"][10]["entry"], "Building Mnemosyne v2 #mnemosyne #projects")
        self.assertEqual(day_data["blocks"][11]["entry"], "Writing unit tests #cs")

    def test_analytics_search(self):
        res = client.get("/analytics/search?tag=cs")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreater(data["total_blocks"], 0)
        self.assertGreater(data["total_hours"], 0)
        self.assertIsInstance(data["results"], list)

    def test_heatmap_endpoint(self):
        res = client.get("/api/heatmap")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers["content-type"], "image/png")
        self.assertGreater(len(res.content), 1000)

    def test_scoped_heatmap(self):
        res = client.get("/api/heatmap?range=7d&date=2026-11-02")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers["content-type"], "image/png")
        self.assertGreater(len(res.content), 500)

        # With category highlight
        res_cat = client.get("/api/heatmap?range=30d&category=1&date=2026-11-02")
        self.assertEqual(res_cat.status_code, 200)
        self.assertEqual(res_cat.headers["content-type"], "image/png")

    def test_heatmap_themes(self):
        curated_themes = [
            "tokyo-night", "catppuccin", "nordic-frost", "cyberpunk",
            "warm-earth", "monochrome", "abyss-ocean", "ayu-dark", "github-dark"
        ]
        for theme in curated_themes:
            res = client.get(f"/api/heatmap?range=7d&date=2026-11-02&theme={theme}")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.headers["content-type"], "image/png")
            self.assertEqual(res.headers.get("x-heatmap-theme"), theme)

    def test_heatmap_palettes_endpoint(self):
        res = client.get("/api/heatmap/palettes")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("themes", data)
        self.assertGreaterEqual(len(data["themes"]), 7)
        theme_ids = [t["id"] for t in data["themes"]]
        self.assertIn("catppuccin", theme_ids)
        self.assertIn("nordic-frost", theme_ids)
        self.assertIn("cyberpunk", theme_ids)
        self.assertIn("warm-earth", theme_ids)
        self.assertIn("monochrome", theme_ids)
        self.assertIn("abyss-ocean", theme_ids)
        
        # Verify Catppuccin palette structure
        cat = next(t for t in data["themes"] if t["id"] == "catppuccin")
        self.assertIn("palette", cat)
        self.assertEqual(cat["palette"]["0"], "#89b4fa")  # Sleep soft blue

    def test_week_endpoint(self):
        # Default 7d: trailing 7 days ending on target date (rightmost column = target date)
        res = client.get("/api/week?date=2026-11-02&view=7d")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data["days"]), 7)
        self.assertEqual(data["days"][0]["date"], "2026-10-27")
        self.assertEqual(data["days"][-1]["date"], "2026-11-02")
        self.assertEqual(data["days"][-1]["weekday"], "Monday")
        self.assertEqual(len(data["days"][0]["blocks"]), 48)

        # 4 Weeks (28 trailing days ending on target date)
        res_4w = client.get("/api/week?date=2026-11-02&view=4w")
        self.assertEqual(res_4w.status_code, 200)
        data_4w = res_4w.json()
        self.assertEqual(len(data_4w["days"]), 28)
        self.assertEqual(data_4w["days"][-1]["date"], "2026-11-02")

        # 12 Weeks (84 trailing days ending on target date)
        res_12w = client.get("/api/week?date=2026-11-02&view=12w")
        self.assertEqual(res_12w.status_code, 200)
        data_12w = res_12w.json()
        self.assertEqual(len(data_12w["days"]), 84)
        self.assertEqual(data_12w["days"][-1]["date"], "2026-11-02")

    def test_tag_directory_endpoint(self):
        res = client.get("/api/tags/directory")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("folders", data)
        self.assertGreaterEqual(data["total_folders"], 10)
        self.assertGreater(data["total_unique_tags"], 0)

        # Check Study folder (category code 1)
        study_folder = next((f for f in data["folders"] if f["category_code"] == 1), None)
        self.assertIsNotNone(study_folder)
        self.assertEqual(study_folder["name"], "Study")
        self.assertEqual(study_folder["color"], "#e65100")
        tag_names = [t["tag"] for t in study_folder["tags"]]
        self.assertIn("cs", tag_names)
        self.assertIn("math", tag_names)

    def test_last_week_endpoint(self):
        res = client.get("/api/last-week?date=2026-11-02")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("today_blocks", data)
        self.assertIn("last_week_blocks", data)
        self.assertEqual(len(data["today_blocks"]), 48)
        self.assertEqual(len(data["last_week_blocks"]), 48)

    def test_suggestions_endpoint(self):
        res = client.get("/api/suggestions?date=2026-11-02&block_index=16&q=cs")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("matching_tags", data)
        self.assertGreater(len(data["matching_tags"]), 0)

    def test_suggestions_hashtag_query(self):
        # Query with explicit #w should return matching tags starting with 'w'
        # and recurrence suggestions should be empty
        res = client.get("/api/suggestions?date=2026-11-02&block_index=16&q=%23w")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("matching_tags", data)
        self.assertEqual(data.get("recurrence_suggestions"), [])
        self.assertIsNone(data.get("last_week_entry"))

    def test_suggestions_mismatched_query_stops_suggesting(self):
        # Query that does not match last week or routines should not suggest them
        res = client.get("/api/suggestions?date=2026-11-02&block_index=16&q=xyzNonExistentQuery999")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("recurrence_suggestions"), [])
        self.assertIsNone(data.get("last_week_entry"))

    def test_stats_endpoint(self):
        res = client.get("/api/stats?date=2026-11-02&range=week")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("category_breakdown", data)
        self.assertIn("top_tags", data)

    def test_top_tags_endpoint(self):
        res = client.get("/api/top-tags?limit=8&days=30&date=2026-11-03")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("tags", data)
        self.assertLessEqual(len(data["tags"]), 8)
        if len(data["tags"]) > 0:
            first = data["tags"][0]
            self.assertIn("tag", first)
            self.assertIn("count", first)
            self.assertIn("color", first)

    def test_tag_edit_and_custom_tags_endpoint(self):
        # 1. Edit / assign a custom tag
        payload = {
            "tag": "neurolab",
            "category_code": 3,
            "reclassify_historical": False
        }
        res = client.post("/api/tags/edit", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["tag"], "neurolab")
        self.assertEqual(data["category_code"], 3)
        self.assertEqual(data["category_name"], "Projects")

        # 2. Check it appears in custom tags
        res_custom = client.get("/api/tags/custom")
        self.assertEqual(res_custom.status_code, 200)
        self.assertIn("neurolab", res_custom.json()["custom_tags"])

        # 3. Clean up custom tag
        res_del = client.delete("/api/tags/custom/neurolab?reclassify=false")
        self.assertEqual(res_del.status_code, 200)
        self.assertTrue(res_del.json()["success"])

    def test_university_course_tags_classification(self):
        from app import parse_entry
        courses = ["math", "cs", "physics", "chemistry", "reading", "college", "exam"]
        for course in courses:
            code, tags = parse_entry(f"Attending lecture #{course}")
            self.assertIn(code, (1, 2), f"Tag #{course} should map to Study/School (1 or 2)")
            self.assertIn(course, tags)

    def test_batch_tag_add_endpoint(self):
        payload = {
            "tags": ["csd1001_test", "mat1003_test"],
            "category_code": 1,
            "reclassify": False
        }
        res = client.post("/api/tags/batch", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertIn("csd1001_test", data["tags_added"])
        self.assertIn("mat1003_test", data["tags_added"])

        # Clean up custom tags
        client.delete("/api/tags/custom/csd1001_test?reclassify=false")
        client.delete("/api/tags/custom/mat1003_test?reclassify=false")

    def test_find_and_replace_endpoint(self):
        # 1. Preview mode (dry_run=True)
        payload = {
            "find_text": "#cs",
            "replace_text": "#csd1001",
            "whole_word_only": True,
            "case_sensitive": False,
            "dry_run": True
        }
        res = client.post("/api/tools/find-replace", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["dry_run"])
        self.assertIn("count", data)
        self.assertIsInstance(data["affected_rows"], list)

        # 2. Test whole-word boundary logic on sample string
        import re
        escaped_find = re.escape("#cs")
        pattern = re.compile(escaped_find + r'(?![a-zA-Z0-9_&])', re.IGNORECASE)
        # Should match #cs
        self.assertTrue(bool(pattern.search("Studying #cs notes")))
        # Should NOT match inside #csd1001
        self.assertIsNone(pattern.search("Studying #csd1001 notes"))

    def test_heatmap_matrix_endpoint(self):
        res = client.get("/api/heatmap/matrix?range=7d&date=2026-11-02")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["range"], "7d")
        self.assertIn("dates", data)
        self.assertIn("bbox", data)
        self.assertIn("grid", data)
        self.assertIn("category_info", data)
        bbox = data["bbox"]
        self.assertIn("left", bbox)
        self.assertIn("right", bbox)
        self.assertIn("top", bbox)
        self.assertIn("bottom", bbox)

    def test_headline_endpoints(self):
        # 1. Save headline
        res = client.post("/api/headline", json={"date": "2026-11-04", "headline": "Test CSD1001 Practical"})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["success"])

        # 2. Retrieve headline
        res = client.get("/api/headline?date=2026-11-04")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["headline"], "Test CSD1001 Practical")

        # 3. Verify in week matrix
        res = client.get("/api/week?date=2026-11-04")
        self.assertEqual(res.status_code, 200)
        days = res.json()["days"]
        target_day = [d for d in days if d["date"] == "2026-11-04"]
        self.assertTrue(len(target_day) > 0)
        self.assertEqual(target_day[0]["headline"], "Test CSD1001 Practical")

    def test_plugins_list_and_toggle(self):
        res = client.get("/api/plugins")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("plugins", data)
        ids = {p["id"] for p in data["plugins"]}
        self.assertIn("timetable_sync", ids)
        self.assertIn("academic_hub", ids)

    def test_timetable_plugin_endpoints(self):
        # Ensure timetable_sync is enabled for test
        client.post("/api/plugins/toggle", json={"plugin_id": "timetable_sync", "enabled": True})

        res = client.get("/api/plugins/timetable_sync/state?date=2026-11-04")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("events", data)
        self.assertIn("auto_suggestions", data)
        self.assertIn("punishments", data)

        # Create & delete a test event
        create_res = client.post("/api/plugins/timetable_sync/events", json={
            "title": "Test Routine #study",
            "days": ["Wednesday"],
            "start_block": 18,
            "end_block": 20,
            "source": "manual"
        })
        self.assertEqual(create_res.status_code, 200)
        evt_id = create_res.json()["event"]["id"]

        sug_res = client.get("/api/plugins/timetable_sync/suggestions?date=2026-11-04")
        self.assertEqual(sug_res.status_code, 200)
        self.assertIn("18", sug_res.json()["blocks"])

        del_res = client.delete(f"/api/plugins/timetable_sync/events/{evt_id}")
        self.assertEqual(del_res.status_code, 200)

    def test_academic_hub_pacing_and_targets_endpoints(self):
        client.post("/api/plugins/toggle", json={"plugin_id": "academic_hub", "enabled": True})

        res = client.get("/api/plugins/academic_hub/pacing?date=2026-11-04")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("courses", data)
        self.assertIn("total_target_hours", data)
        self.assertIn("total_actual_hours", data)

        new_targets = {"#cs101": 10.0, "#math201": 7.0}
        res = client.post("/api/plugins/academic_hub/targets", json={"targets": new_targets})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["success"])

        res = client.get("/api/plugins/academic_hub/pacing?date=2026-11-04")
        self.assertEqual(res.status_code, 200)
        courses = {c["tag"]: c for c in res.json()["courses"]}
        self.assertEqual(courses["#cs101"]["target_hours"], 10.0)

    def test_chronobiology_endpoint(self):
        res = client.get("/api/chronobiology?days=30&date=2026-11-04")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("avg_sleep_hours", data)
        self.assertIn("social_jetlag_minutes", data)
        self.assertIn("chronotype", data)
        self.assertIn("peak_focus_window", data)
        self.assertIn("diurnal_profile", data)
        self.assertEqual(len(data["diurnal_profile"]), 48)

    def test_obsidian_sync_endpoint(self):
        import tempfile
        from app import data_engine, DATA_DIR
        from plugins.obsidian_sync.plugin import perform_sync
        with tempfile.TemporaryDirectory() as tmp_vault:
            data = perform_sync("2026-11-04", data_engine, tmp_vault, DATA_DIR)
            self.assertTrue(data["success"])
            self.assertIn("file_path", data)
            self.assertTrue(os.path.exists(data["file_path"]))

    def test_extended_stats_endpoint(self):
        res = client.get("/api/stats/extended?days=30&date=2026-11-04")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("deep_work_hours", data)
        self.assertIn("shallow_work_hours", data)
        self.assertIn("deep_shallow_ratio", data)
        self.assertIn("focus_density_pct", data)
        self.assertIn("sri_score", data)
        self.assertIn("sri_status", data)
        self.assertIn("day_rhythm", data)
        self.assertEqual(len(data["day_rhythm"]), 7)
        self.assertIn("quadrant_data", data)
        self.assertEqual(len(data["quadrant_data"]), 4)
        self.assertIn("lifetime_days", data)
        self.assertIn("lifetime_hours", data)

    def test_releases_endpoint(self):
        res = client.get("/api/system/releases")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["current_version"], "2.7.0")
        self.assertEqual(data["current_codename"], "Erato")
        self.assertEqual(data["current_sub_codename"], "Nemo")
        self.assertTrue(len(data["releases"]) >= 8)

    def test_settings_endpoints(self):
        # 1. Test GET /api/settings
        res = client.get("/api/settings")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("obsidian_vault_dir", data)
        self.assertIn("obsidian_sync_enabled", data)
        self.assertIn("obsidian_vault_exists", data)
        self.assertIn("git_sync_enabled", data)
        self.assertIn("data_dir", data)
        self.assertIn("total_log_records", data)
        self.assertTrue(data["data_file_exists"])

        # 2. Test POST /api/settings
        update_payload = {
            "obsidian_vault_dir": data["obsidian_vault_dir"],
            "obsidian_sync_enabled": True,
            "git_sync_enabled": False
        }
        post_res = client.post("/api/settings", json=update_payload)
        self.assertEqual(post_res.status_code, 200)
        post_data = post_res.json()
        self.assertTrue(post_data["success"])
        self.assertEqual(post_data["settings"]["obsidian_sync_enabled"], True)
        self.assertEqual(post_data["settings"]["git_sync_enabled"], False)

    def test_export_backup_endpoint(self):
        res = client.get("/api/export/backup")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/csv", res.headers.get("content-type", ""))
        self.assertTrue(len(res.content) > 100)

    def test_custom_categories_lifecycle_and_protection(self):
        # 1. Protected system codes cannot be deleted or repurposed
        for protected in (-2, -1, 0):
            del_res = client.delete(f"/api/categories/{protected}")
            self.assertEqual(del_res.status_code, 400)

        rename_unfilled = client.post("/api/categories", json={
            "code": -2, "name": "Hacked", "color": "#111111", "emoji": "X"
        })
        self.assertEqual(rename_unfilled.status_code, 400)

        # 2. Create custom category (auto-assigned code >= 10)
        create_res = client.post("/api/categories", json={
            "name": "Phase4 Test Cat",
            "color": "#12ab34",
            "emoji": "🧪",
            "description": "Temporary test category"
        })
        self.assertEqual(create_res.status_code, 200)
        created = create_res.json()
        self.assertTrue(created["success"])
        code = created["code"]
        self.assertGreaterEqual(code, 10)

        try:
            # 3. Update custom category
            upd_res = client.post("/api/categories", json={
                "code": code,
                "name": "Phase4 Renamed",
                "color": "#abcdef",
                "emoji": "🔬"
            })
            self.assertEqual(upd_res.status_code, 200)
            self.assertEqual(upd_res.json()["category"]["name"], "Phase4 Renamed")
        finally:
            # 4. Delete custom category
            del_res = client.delete(f"/api/categories/{code}")
            self.assertEqual(del_res.status_code, 200)
            self.assertTrue(del_res.json()["success"])

    def test_diagnostics_endpoint(self):
        res = client.get("/api/system/diagnostics")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["app_version"], "2.7.0")
        self.assertIn("os", data)
        self.assertIn("python_version", data)
        self.assertIn("data_files", data)
        self.assertIn("active_plugins", data)

    def test_frozen_path_resolution_and_heatmap_location(self):
        from unittest.mock import patch
        from app import DATA_DIR, HEATMAP_PATH, STATIC_DIR, get_bundle_dir, get_default_data_dir

        self.assertEqual(os.path.dirname(HEATMAP_PATH), DATA_DIR)
        self.assertNotEqual(os.path.dirname(HEATMAP_PATH), STATIC_DIR)

        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "_MEIPASS", "/tmp/meipass_test", create=True):
            self.assertEqual(get_bundle_dir(), "/tmp/meipass_test")
            with patch.dict(os.environ, {"MNEMOSYNE_DATA_DIR": "/tmp/custom_mnemo_data"}, clear=False):
                self.assertEqual(get_default_data_dir("/tmp/meipass_test"), "/tmp/custom_mnemo_data")

        hm_static = client.get("/static/heatmap.png")
        self.assertEqual(hm_static.status_code, 200)
        self.assertEqual(hm_static.headers.get("content-type"), "image/png")

    def test_reset_empty_db_and_import_backup(self):
        from app import (
            data_engine, DATA_DIR, CSV_PATH, CONFIG_FILE,
            HEADLINES_FILE, COURSE_TARGETS_FILE
        )
        saved_files = {}
        for path in (CSV_PATH, CONFIG_FILE, HEADLINES_FILE, COURSE_TARGETS_FILE):
            if os.path.exists(path):
                with open(path, "rb") as f:
                    saved_files[path] = f.read()

        created_backups = []
        try:
            # 1. Reset to empty state
            reset_res = client.post("/api/data/reset", json={"keep_tags": True})
            self.assertEqual(reset_res.status_code, 200)
            reset_data = reset_res.json()
            self.assertTrue(reset_data["success"])
            self.assertFalse(reset_data["is_sample_data"])
            if reset_data.get("backup_path"):
                created_backups.append(os.path.join(DATA_DIR, reset_data["backup_path"]))

            # 2. Verify empty-DB safety across analytics & plugins
            empty_endpoints = [
                "/api/stats?days=30",
                "/api/stats/extended?days=30",
                "/api/chronobiology",
                "/api/plugins/circadian_sleep/summary",
                "/api/plugins/calendar_horizons/month?year=2026&month=12",
                "/api/plugins/calendar_horizons/year?year=2026",
            ]
            for ep in empty_endpoints:
                r = client.get(ep)
                self.assertEqual(r.status_code, 200, f"Empty DB failed on {ep}: {r.text}")

            hm_res = client.get("/api/heatmap?days=7")
            self.assertEqual(hm_res.status_code, 200)
            self.assertEqual(hm_res.headers.get("content-type"), "image/png")

            # 3. Malformed CSV import must return 400
            bad_csv = b"wrong,header\n2026-12-01,0\n"
            bad_res = client.post(
                "/api/import/backup",
                files={"file": ("bad.csv", bad_csv, "text/csv")}
            )
            self.assertEqual(bad_res.status_code, 400)

            # 4. Valid CSV import must succeed
            good_csv = (
                "date,block_index,time_label,entry,primary_category_code,all_tags_array\n"
                "2026-12-01,0,0000 - 0030,Sleeping #asleep,0,[\"#asleep\"]\n"
            ).encode("utf-8")
            good_res = client.post(
                "/api/import/backup",
                files={"file": ("good.csv", good_csv, "text/csv")}
            )
            self.assertEqual(good_res.status_code, 200)
            good_data = good_res.json()
            self.assertTrue(good_data["success"])
            self.assertEqual(good_data["imported_rows"], 1)
            if good_data.get("backup_path"):
                created_backups.append(os.path.join(DATA_DIR, good_data["backup_path"]))
        finally:
            for path, raw in saved_files.items():
                with open(path, "wb") as f:
                    f.write(raw)
            for bpath in created_backups:
                if os.path.exists(bpath):
                    os.remove(bpath)
            data_engine.load()

if __name__ == "__main__":
    unittest.main()

