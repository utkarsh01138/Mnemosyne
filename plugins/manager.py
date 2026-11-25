"""
Plugin discovery, lifecycle management, and hook execution for Project Mnemosyne.
"""
import os
import sys
import json
import logging
import importlib.util
from typing import Dict, Any, List, Optional
from fastapi import FastAPI

logger = logging.getLogger("mnemosyne.plugins")


class PluginManager:
    def __init__(self, plugins_dir: str, config_file: str):
        self.plugins_dir = os.path.abspath(plugins_dir)
        self.config_file = os.path.abspath(config_file)
        self.discovered: Dict[str, Dict[str, Any]] = {}
        self.active_instances: Dict[str, Any] = {}
        self.app: Optional[FastAPI] = None
        self.data_engine: Any = None

    def discover_plugins(self) -> Dict[str, Dict[str, Any]]:
        """Scan plugins directory for available plugins."""
        if not os.path.isdir(self.plugins_dir):
            return {}

        discovered = {}
        for item in os.listdir(self.plugins_dir):
            item_path = os.path.join(self.plugins_dir, item)
            
            # Case 1: Directory plugin (e.g. plugins/obsidian_sync/)
            if os.path.isdir(item_path):
                if item.startswith("__") or item == "venv":
                    continue
                manifest_path = os.path.join(item_path, "manifest.json")
                manifest = {}
                if os.path.isfile(manifest_path):
                    try:
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            manifest = json.load(f)
                    except Exception as e:
                        logger.warning(f"Failed to read manifest at {manifest_path}: {e}")
                
                plugin_id = manifest.get("id", item)
                manifest["id"] = plugin_id
                manifest.setdefault("name", item.replace("_", " ").title())
                manifest.setdefault("version", "1.0.0")
                manifest.setdefault("description", "")
                manifest.setdefault("default_enabled", False)
                manifest.setdefault("settings_schema", [])
                
                entry_point = None
                for candidate in ["plugin.py", "__init__.py"]:
                    p = os.path.join(item_path, candidate)
                    if os.path.isfile(p):
                        entry_point = p
                        break
                
                discovered[plugin_id] = {
                    "id": plugin_id,
                    "manifest": manifest,
                    "entry_point": entry_point,
                    "is_dir": True,
                    "dir_path": item_path
                }

            # Case 2: Standalone python script plugin (e.g. plugins/personal_sync.py)
            elif os.path.isfile(item_path) and item.endswith(".py"):
                if item in ("base.py", "manager.py", "__init__.py"):
                    continue
                plugin_id = os.path.splitext(item)[0]
                manifest = {
                    "id": plugin_id,
                    "name": plugin_id.replace("_", " ").title(),
                    "version": "1.0.0",
                    "description": f"Standalone script plugin: {item}",
                    "default_enabled": False,
                    "settings_schema": []
                }
                discovered[plugin_id] = {
                    "id": plugin_id,
                    "manifest": manifest,
                    "entry_point": item_path,
                    "is_dir": False,
                    "dir_path": self.plugins_dir
                }

        self.discovered = discovered
        return discovered

    def load_config(self) -> Dict[str, Any]:
        """Read config file safely."""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8-sig") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Could not read config at {self.config_file}: {e}")
        return {}

    def save_config(self, cfg: Dict[str, Any]) -> None:
        """Save configuration atomically."""
        os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
        tmp = self.config_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.config_file)

    def initialize(self, app: FastAPI, data_engine: Any) -> None:
        """Discover, resolve enabled status, and register active plugins."""
        self.app = app
        self.data_engine = data_engine
        self.discover_plugins()

        cfg = self.load_config()
        enabled_plugins: Optional[List[str]] = cfg.get("enabled_plugins")
        
        # Legacy migration / first run fallback
        if enabled_plugins is None:
            enabled_plugins = []
            if cfg.get("obsidian_sync_enabled", False):
                enabled_plugins.append("obsidian_sync")
            if cfg.get("git_sync_enabled", False):
                enabled_plugins.append("git_sync")
            for pid, pdata in self.discovered.items():
                if pdata["manifest"].get("default_enabled", False) and pid not in enabled_plugins:
                    enabled_plugins.append(pid)
            cfg["enabled_plugins"] = enabled_plugins
            self.save_config(cfg)

        plugin_settings = cfg.get("plugin_settings", {})

        for pid in enabled_plugins:
            if pid in self.discovered:
                self._load_and_register(pid, plugin_settings.get(pid, {}), cfg)

    def _load_and_register(self, plugin_id: str, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> bool:
        pdata = self.discovered.get(plugin_id)
        if not pdata or not pdata.get("entry_point"):
            return False

        entry_point = pdata["entry_point"]
        try:
            module_name = f"mnemosyne_plugin_{plugin_id}"
            spec = importlib.util.spec_from_file_location(module_name, entry_point)
            if not spec or not spec.loader:
                logger.error(f"Cannot load spec for plugin {plugin_id} at {entry_point}")
                return False

            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)

            # Check if plugin defines an instantiated class or a register function
            instance = None
            if hasattr(module, "Plugin") and callable(module.Plugin):
                instance = module.Plugin(pdata["manifest"])
                if hasattr(instance, "register"):
                    instance.register(self.app, self.data_engine, plugin_config, global_config)
            elif hasattr(module, "register") and callable(module.register):
                instance = module
                module.register(self.app, self.data_engine, plugin_config, global_config)
            else:
                logger.warning(f"Plugin {plugin_id} has no register() hook.")

            self.active_instances[plugin_id] = instance
            print(f"[Plugins] Successfully registered: {pdata['manifest'].get('name', plugin_id)} ({plugin_id})")
            return True
        except Exception as e:
            logger.error(f"[Plugins] Failed to register plugin {plugin_id}: {e}", exc_info=True)
            return False

    def is_plugin_enabled(self, plugin_id: str) -> bool:
        cfg = self.load_config()
        return plugin_id in cfg.get("enabled_plugins", [])

    def toggle_plugin(self, plugin_id: str, enable: bool) -> bool:
        """Enable or disable a plugin, persist to config, and activate/deactivate immediately."""
        cfg = self.load_config()
        enabled = set(cfg.get("enabled_plugins", []))
        plugin_settings = cfg.get("plugin_settings", {})

        if enable:
            enabled.add(plugin_id)
            # Hot-load and register immediately if not already active
            if plugin_id not in self.active_instances and self.app is not None:
                self._load_and_register(plugin_id, plugin_settings.get(plugin_id, {}), cfg)
        else:
            enabled.discard(plugin_id)
            if plugin_id in self.active_instances:
                inst = self.active_instances.pop(plugin_id)
                if hasattr(inst, "on_shutdown") and callable(inst.on_shutdown):
                    try:
                        inst.on_shutdown()
                    except Exception:
                        pass
        
        cfg["enabled_plugins"] = sorted(list(enabled))
        
        # Keep legacy sync flags synchronized
        if plugin_id == "obsidian_sync":
            cfg["obsidian_sync_enabled"] = enable
        elif plugin_id == "git_sync":
            cfg["git_sync_enabled"] = enable

        self.save_config(cfg)
        return True

    def get_plugin_list(self) -> List[Dict[str, Any]]:
        """Return catalog of all discovered plugins with enabled state and settings."""
        self.discover_plugins()
        cfg = self.load_config()
        enabled = set(cfg.get("enabled_plugins", []))
        plugin_settings = cfg.get("plugin_settings", {})

        result = []
        for pid, pdata in self.discovered.items():
            manifest = pdata["manifest"]
            current_settings = plugin_settings.get(pid, {})
            # Merge with defaults from schema if missing
            for field in manifest.get("settings_schema", []):
                key = field.get("key")
                if key and key not in current_settings and "default" in field:
                    current_settings[key] = field["default"]

            # Obsidian sync legacy fallback
            if pid == "obsidian_sync" and not current_settings.get("vault_dir") and cfg.get("obsidian_vault_dir"):
                current_settings["vault_dir"] = cfg["obsidian_vault_dir"]

            result.append({
                "id": pid,
                "name": manifest.get("name", pid),
                "version": manifest.get("version", "1.0.0"),
                "description": manifest.get("description", ""),
                "author": manifest.get("author", ""),
                "enabled": pid in enabled,
                "configurable": manifest.get("configurable", True),
                "settings_schema": manifest.get("settings_schema", []),
                "settings": current_settings
            })
        return result

    def save_plugin_settings(self, plugin_id: str, settings: Dict[str, Any]) -> bool:
        cfg = self.load_config()
        plugin_settings = cfg.setdefault("plugin_settings", {})
        plugin_settings[plugin_id] = settings
        
        # Legacy key sync
        if plugin_id == "obsidian_sync" and "vault_dir" in settings:
            cfg["obsidian_vault_dir"] = settings["vault_dir"]
        
        self.save_config(cfg)

        # Live update running plugin instance if active
        if plugin_id in self.active_instances:
            inst = self.active_instances[plugin_id]
            if hasattr(inst, "on_settings_update") and callable(inst.on_settings_update):
                try:
                    inst.on_settings_update(settings)
                except Exception as e:
                    logger.warning(f"Error calling on_settings_update for plugin {plugin_id}: {e}")
            elif hasattr(inst, "config") and isinstance(inst.config, dict):
                inst.config.update(settings)

        return True

    def dispatch_on_block_save(self, date_str: str, block_index: int, entry: str, category_code: int) -> None:
        """Dispatch save event to all active plugins."""
        for pid, instance in self.active_instances.items():
            if hasattr(instance, "on_block_save") and callable(instance.on_block_save):
                try:
                    instance.on_block_save(date_str, block_index, entry, category_code)
                except Exception as e:
                    logger.warning(f"Error in on_block_save for plugin {pid}: {e}")
