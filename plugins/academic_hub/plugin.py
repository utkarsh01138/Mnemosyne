"""
Academic & Coursework Hub Plugin for Project Mnemosyne.

Groups university & semester-specific tools:
- Coursework & Weekly Goal Pacing
- Weekly Course Target Allocations
- Batch Semester Course Tag Registration
"""
import os
import json
import datetime
import logging
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, Query
from pydantic import BaseModel

from plugins.base import BasePlugin

logger = logging.getLogger("mnemosyne.plugins.academic_hub")


class CourseTargetsPayload(BaseModel):
    targets: Dict[str, float]


class AcademicHubPlugin(BasePlugin):
    id = "academic_hub"
    name = "Academic & Coursework Hub"
    version = "1.0.0"
    description = "Semester course pacing targets and batch course tag registration."

    def __init__(self, manifest: Optional[Dict[str, Any]] = None):
        super().__init__(manifest)
        self.data_engine: Any = None
        self.data_dir: str = ""
        self.targets_file: str = ""

    def register(self, app: FastAPI, data_engine: Any, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> None:
        self.data_engine = data_engine
        self.data_dir = os.path.dirname(os.path.abspath(data_engine.csv_path))
        self.targets_file = os.path.join(self.data_dir, "course_targets.json")

        @app.get("/api/plugins/academic_hub/pacing")
        def get_academic_pacing(date: Optional[str] = Query(None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")):
            ref_date = date.strip() if date and date.strip() else datetime.date.today().isoformat()
            return self.data_engine.get_course_pacing(ref_date)

        @app.post("/api/plugins/academic_hub/targets")
        def save_academic_targets(payload: CourseTargetsPayload):
            os.makedirs(os.path.dirname(self.targets_file), exist_ok=True)
            tmp = self.targets_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload.targets, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.targets_file)
            return {"success": True, "targets": payload.targets}

        logger.info("[AcademicHub] Registered endpoints (/api/plugins/academic_hub/*)")


Plugin = AcademicHubPlugin
