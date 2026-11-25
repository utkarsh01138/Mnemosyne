#!/usr/bin/env python3
"""
Project Mnemosyne v2 — Interactive Installer & Plugin Configurator
Allows users to configure core directories and selectively enable/disable feature plugins.
"""
import os
import sys
import json
import argparse
from typing import Dict, Any, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
PLUGINS_DIR = os.path.join(BASE_DIR, "plugins")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")


def load_config() -> Dict[str, Any]:
    os.makedirs(DATA_DIR, exist_ok=True)
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8-sig") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "obsidian_vault_dir": "",
        "obsidian_sync_enabled": False,
        "git_sync_enabled": False,
        "enabled_plugins": ["obsidian_sync"],
        "plugin_settings": {}
    }


def save_config(cfg: Dict[str, Any]):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CONFIG_FILE)


def discover_plugins() -> List[Dict[str, Any]]:
    if not os.path.isdir(PLUGINS_DIR):
        return []
    plugins = []
    for item in sorted(os.listdir(PLUGINS_DIR)):
        item_path = os.path.join(PLUGINS_DIR, item)
        if os.path.isdir(item_path):
            if item.startswith("__") or item == "venv":
                continue
            manifest_path = os.path.join(item_path, "manifest.json")
            manifest = {}
            if os.path.isfile(manifest_path):
                try:
                    with open(manifest_path, "r", encoding="utf-8") as f:
                        manifest = json.load(f)
                except Exception:
                    pass
            pid = manifest.get("id", item)
            plugins.append({
                "id": pid,
                "name": manifest.get("name", item.replace("_", " ").title()),
                "version": manifest.get("version", "1.0.0"),
                "description": manifest.get("description", ""),
                "default_enabled": manifest.get("default_enabled", False),
                "settings_schema": manifest.get("settings_schema", [])
            })
        elif os.path.isfile(item_path) and item.endswith(".py") and item not in ("base.py", "manager.py", "__init__.py"):
            pid = os.path.splitext(item)[0]
            plugins.append({
                "id": pid,
                "name": pid.replace("_", " ").title(),
                "version": "1.0.0",
                "description": f"Standalone script: {item}",
                "default_enabled": False,
                "settings_schema": []
            })
    return plugins


def prompt_yn(question: str, default: bool = True) -> bool:
    hint = "[Y/n]" if default else "[y/N]"
    try:
        ans = input(f"{question} {hint}: ").strip().lower()
        if not ans:
            return default
        return ans in ("y", "yes", "true", "1")
    except (KeyboardInterrupt, EOFError):
        print("\nAborted.")
        sys.exit(0)


def prompt_text(question: str, default: str = "") -> str:
    try:
        hint = f" [{default}]" if default else ""
        ans = input(f"{question}{hint}: ").strip()
        if not ans:
            return default
        return ans
    except (KeyboardInterrupt, EOFError):
        print("\nAborted.")
        sys.exit(0)


def run_interactive_installer():
    print("=" * 66)
    print("  🏛️  Project Mnemosyne v2 — Setup & Plugin Installer")
    print("=" * 66)
    print("Configure your local data storage and select which extensions to enable.\n")

    cfg = load_config()
    enabled_plugins = set(cfg.get("enabled_plugins", ["obsidian_sync"]))
    plugin_settings = cfg.get("plugin_settings", {})

    plugins = discover_plugins()

    print("--- Available Plugins & Feature Modules ---\n")
    new_enabled = []

    for p in plugins:
        pid = p["id"]
        is_currently_enabled = pid in enabled_plugins
        print(f"📦 {p['name']} (v{p['version']}) [id: {pid}]")
        if p["description"]:
            print(f"   {p['description']}")
        
        enable = prompt_yn(f"   Enable {p['name']}?", default=is_currently_enabled)
        if enable:
            new_enabled.append(pid)
            # Check if plugin has configurable settings
            settings_schema = p.get("settings_schema", [])
            if settings_schema:
                curr_p_settings = plugin_settings.setdefault(pid, {})
                for field in settings_schema:
                    key = field.get("key")
                    label = field.get("label", key)
                    field_type = field.get("type", "string")
                    default_val = curr_p_settings.get(key, field.get("default", ""))
                    if pid == "obsidian_sync" and key == "vault_dir" and not default_val:
                        default_val = cfg.get("obsidian_vault_dir", "")

                    if field_type == "boolean":
                        val = prompt_yn(f"   ⚙️  {label}", default=bool(default_val))
                    elif field_type == "select" or "options" in field:
                        options = field.get("options", [])
                        opt_str = f" ({'/'.join(options)})" if options else ""
                        val = prompt_text(f"   ⚙️  {label}{opt_str}", default=str(default_val))
                        if options and val not in options:
                            print(f"      Note: '{val}' not in suggested options {options}, using anyway.")
                    elif field_type == "number":
                        num_str = prompt_text(f"   ⚙️  {label}", default=str(default_val))
                        try:
                            val = float(num_str) if "." in num_str else int(num_str)
                        except ValueError:
                            val = default_val
                    else:
                        val = prompt_text(f"   ⚙️  {label}", default=str(default_val))

                    curr_p_settings[key] = val
                    if pid == "obsidian_sync" and key == "vault_dir":
                        cfg["obsidian_vault_dir"] = val
        print()

    # Git auto-saver setting
    print("--- 🛡️ Private Data Versioning ---")
    git_enabled = prompt_yn(
        "Enable automated background Git commits for data/?\n(Recommended: leave OFF if keeping entire repo public)",
        default=cfg.get("git_sync_enabled", False)
    )
    cfg["git_sync_enabled"] = git_enabled

    # Sync back to config
    cfg["enabled_plugins"] = new_enabled
    cfg["obsidian_sync_enabled"] = "obsidian_sync" in new_enabled
    cfg["plugin_settings"] = plugin_settings
    save_config(cfg)

    print("\n" + "=" * 66)
    print("  ✅ Configuration saved successfully to data/config.json!")
    print(f"  Active plugins: {', '.join(new_enabled) if new_enabled else 'None'}")
    print("=" * 66)
    print("\nYou can start Project Mnemosyne now with:")
    print("  ./run.sh          (Linux/macOS)")
    print("  run.bat           (Windows Explorer)")
    print("  python run.py -o  (Terminal with auto-browser launch)")


def main():
    parser = argparse.ArgumentParser(description="Project Mnemosyne Installer & Plugin Manager")
    parser.add_argument("--list", action="store_true", help="List discovered plugins and exit")
    parser.add_argument("--defaults", action="store_true", help="Apply recommended defaults without prompting")
    parser.add_argument("--enable", metavar="PLUGIN_ID", help="Enable a plugin by id")
    parser.add_argument("--disable", metavar="PLUGIN_ID", help="Disable a plugin by id")
    parser.add_argument("--set", nargs=3, metavar=("PLUGIN_ID", "KEY", "VALUE"), help="Set a configuration key for a plugin")
    args = parser.parse_args()

    if args.list:
        plugins = discover_plugins()
        cfg = load_config()
        enabled = set(cfg.get("enabled_plugins", []))
        print("Discovered plugins in plugins/:")
        for p in plugins:
            status = "ENABLED" if p["id"] in enabled else "DISABLED"
            print(f" - [{status}] {p['name']} ({p['id']}): {p['description']}")
        return

    if args.enable:
        pid = args.enable.strip()
        plugins = {p["id"] for p in discover_plugins()}
        if pid not in plugins:
            print(f"Error: plugin '{pid}' not found in plugins/ directory.")
            sys.exit(1)
        cfg = load_config()
        enabled = set(cfg.get("enabled_plugins", []))
        enabled.add(pid)
        cfg["enabled_plugins"] = sorted(list(enabled))
        if pid == "obsidian_sync":
            cfg["obsidian_sync_enabled"] = True
        elif pid == "git_sync":
            cfg["git_sync_enabled"] = True
        save_config(cfg)
        print(f"✅ Plugin '{pid}' enabled successfully.")
        return

    if args.disable:
        pid = args.disable.strip()
        cfg = load_config()
        enabled = set(cfg.get("enabled_plugins", []))
        enabled.discard(pid)
        cfg["enabled_plugins"] = sorted(list(enabled))
        if pid == "obsidian_sync":
            cfg["obsidian_sync_enabled"] = False
        elif pid == "git_sync":
            cfg["git_sync_enabled"] = False
        save_config(cfg)
        print(f"✅ Plugin '{pid}' disabled successfully.")
        return

    if args.set:
        pid, key, val = args.set[0].strip(), args.set[1].strip(), args.set[2].strip()
        cfg = load_config()
        p_settings = cfg.setdefault("plugin_settings", {}).setdefault(pid, {})
        # Type casting heuristic
        if val.lower() in ("true", "yes", "1"):
            p_settings[key] = True
        elif val.lower() in ("false", "no", "0"):
            p_settings[key] = False
        else:
            try:
                p_settings[key] = float(val) if "." in val else int(val)
            except ValueError:
                p_settings[key] = val
        if pid == "obsidian_sync" and key == "vault_dir":
            cfg["obsidian_vault_dir"] = val
        save_config(cfg)
        print(f"✅ Updated {pid}.{key} = {p_settings[key]}")
        return

    if args.defaults:
        cfg = load_config()
        plugins = discover_plugins()
        enabled = [p["id"] for p in plugins if p.get("default_enabled", False)]
        cfg["enabled_plugins"] = enabled
        save_config(cfg)
        print("Default plugins configured:", enabled)
        return

    run_interactive_installer()


if __name__ == "__main__":
    main()
