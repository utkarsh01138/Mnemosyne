"""
Text-Expander & Tag Macro Engine Plugin for Project Mnemosyne.
Manages shorthand expansions and deterministic keyword auto-tagging rules stored in data/tag_macros.json.
"""
import os
import json
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from plugins.base import BasePlugin

DEFAULT_MACROS_DATA = {
    "macros": [
        {"trigger": "gym", "expansion": "Workout #gym #exercise"},
        {"trigger": "wfh", "expansion": "Work From Home #work"},
        {"trigger": "nap", "expansion": "Power Nap #nap"},
        {"trigger": "read", "expansion": "Reading #reading #study"}
    ],
    "auto_rules": [
        {"keyword": "workout", "append_tags": "#exercise"},
        {"keyword": "lecture", "append_tags": "#study"}
    ]
}


class MacroRuleItem(BaseModel):
    trigger: str
    expansion: str


class AutoTagRuleItem(BaseModel):
    keyword: str
    append_tags: str


class SaveMacrosRequest(BaseModel):
    macros: List[MacroRuleItem]
    auto_rules: List[AutoTagRuleItem]


class TagMacrosPlugin(BasePlugin):
    def __init__(self, manifest: Optional[Dict[str, Any]] = None):
        super().__init__(manifest)
        self.config: Dict[str, Any] = {}
        self.data_dir: str = "data"
        self.macros_file: str = ""
        self._active: bool = False

    def register(self, app: FastAPI, data_engine: Any, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> None:
        self.config = {
            "expand_on_space": bool(plugin_config.get("expand_on_space", True)),
            "auto_tag_on_save": bool(plugin_config.get("auto_tag_on_save", True))
        }
        self.data_dir = getattr(
            data_engine,
            "data_dir",
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
        )
        self.macros_file = os.path.join(self.data_dir, "tag_macros.json")
        self._ensure_macros_file()
        self._active = True

        @app.get("/api/plugins/tag_macros/macros")
        def get_macros():
            if not self._active:
                raise HTTPException(status_code=403, detail="Text-Expander & Tag Macro Engine plugin is disabled.")
            data = self._load_macros()
            return {
                "macros": data.get("macros", []),
                "auto_rules": data.get("auto_rules", []),
                "config": self.config
            }

        @app.post("/api/plugins/tag_macros/macros")
        def save_macros(payload: SaveMacrosRequest):
            if not self._active:
                raise HTTPException(status_code=403, detail="Text-Expander & Tag Macro Engine plugin is disabled.")
            clean_macros = [
                {"trigger": m.trigger.strip(), "expansion": m.expansion.strip()}
                for m in payload.macros if m.trigger.strip() and m.expansion.strip()
            ]
            clean_rules = [
                {"keyword": r.keyword.strip(), "append_tags": r.append_tags.strip()}
                for r in payload.auto_rules if r.keyword.strip() and r.append_tags.strip()
            ]
            data = {"macros": clean_macros, "auto_rules": clean_rules}
            self._save_macros(data)
            return {"success": True, **data}

    def on_settings_update(self, new_config: Dict[str, Any]) -> None:
        if "expand_on_space" in new_config:
            self.config["expand_on_space"] = bool(new_config["expand_on_space"])
        if "auto_tag_on_save" in new_config:
            self.config["auto_tag_on_save"] = bool(new_config["auto_tag_on_save"])

    def on_shutdown(self) -> None:
        self._active = False

    def _ensure_macros_file(self) -> None:
        if not os.path.exists(self.macros_file):
            os.makedirs(self.data_dir, exist_ok=True)
            self._save_macros(DEFAULT_MACROS_DATA)

    def _load_macros(self) -> Dict[str, Any]:
        self._ensure_macros_file()
        try:
            with open(self.macros_file, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return DEFAULT_MACROS_DATA

    def _save_macros(self, data: Dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self.macros_file), exist_ok=True)
        tmp = self.macros_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.macros_file)


Plugin = TagMacrosPlugin
