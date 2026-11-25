"""
Base definitions and interfaces for Project Mnemosyne plugins.
"""
from typing import Dict, Any, Optional
from fastapi import FastAPI

class BasePlugin:
    """
    Abstract base class for Mnemosyne plugins.
    Plugins can subclass this, or simply provide module-level hooks.
    """
    id: str = "base_plugin"
    name: str = "Base Plugin"
    version: str = "1.0.0"
    description: str = ""
    author: str = ""
    default_enabled: bool = False
    configurable: bool = True

    def __init__(self, manifest: Optional[Dict[str, Any]] = None):
        if manifest:
            self.id = manifest.get("id", self.id)
            self.name = manifest.get("name", self.name)
            self.version = manifest.get("version", self.version)
            self.description = manifest.get("description", self.description)
            self.author = manifest.get("author", self.author)
            self.default_enabled = manifest.get("default_enabled", self.default_enabled)
            self.configurable = manifest.get("configurable", self.configurable)
            self.settings_schema = manifest.get("settings_schema", [])
        else:
            self.settings_schema = []

    def register(self, app: FastAPI, data_engine: Any, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> None:
        """
        Called when the plugin is loaded during application startup.
        Use this to attach FastAPI routers, register background workers, or inject hooks.
        """
        pass

    def on_block_save(self, date_str: str, block_index: int, entry: str, category_code: int) -> None:
        """Optional hook triggered when a block is saved or updated."""
        pass

    def on_settings_update(self, new_config: Dict[str, Any]) -> None:
        """Optional hook triggered when plugin settings are modified in the UI or CLI."""
        if hasattr(self, "config") and isinstance(self.config, dict):
            self.config.update(new_config)

    def on_shutdown(self) -> None:
        """Optional cleanup hook when server terminates."""
        pass
