# Project Mnemosyne — Plugins Architecture

This directory hosts first-party feature plugins and private local extension modules for Project Mnemosyne.

## Built-in First-Party Plugins

| Plugin ID | Name | Description | Key Features |
|:---:|:---|:---|:---|
| `obsidian_sync` | **Obsidian Vault Sync** | Daily note integration with local Obsidian vaults | Auto-checks `[[Project Mnemosyne|Mnemosyne]]` habit box, formats 48-block daily summaries into `07_Journals/`. |
| `git_sync` | **Git Repository Auto-Sync** | Background version control for your logs | Non-blocking debounced worker committing changes to remote Git repository with cross-platform deadlock protection. |
| `timetable_sync` | **Timetable & Calendar Sync** | Universal schedule and lecture ingestion | Ingests `.ics` iCalendar subscription feeds (Google Calendar, Outlook, Canvas) or local `.ics` files into the 48-block weekly recurring template. |
| `gdrive_backup` | **Cloud & Local Backup** | Automated snapshots of `data/` | Creates timestamped zip archives. Supports Google Drive Cloud API (minimal `drive.file` scope) or local mirror destination (OneDrive, Dropbox, USB). |

---

## Directory Structure

Each plugin can be organized either as:
1. **A dedicated folder** (recommended for formal plugins):
   ```text
   plugins/
   └── my_plugin/
       ├── manifest.json       # Metadata & settings schema
       └── plugin.py           # Backend registration hook & routes
   ```
2. **A single Python script** (ideal for quick local hacks):
   ```text
   plugins/
   └── personal_status_bar.py  # Must define `def register(app, data_engine, config): ...`
   ```

---

## 🔒 Private & Personal Extensions

To empower personal customizations (e.g. university timetables, private cloud endpoints, notification bots) without leaking secrets to public GitHub repositories, the following paths are **strictly ignored by `.gitignore`**:

* `plugins/custom/`
* `plugins/personal/`
* `plugins/local/`
* `plugins/*_personal/`
* `plugins/*_local/`
* `plugins/personal_*.py`
* `plugins/local_*.py`

---

## The Plugin Contract

### 1. `manifest.json`
```json
{
  "id": "my_plugin",
  "name": "My Custom Plugin",
  "version": "1.0.0",
  "description": "Short explanation of what this plugin provides.",
  "author": "Your Name",
  "default_enabled": true,
  "configurable": true,
  "settings_schema": [
    {
      "key": "webhook_url",
      "type": "string",
      "label": "Webhook URL",
      "description": "Target endpoint to receive notifications",
      "placeholder": "https://example.com/webhook"
    },
    {
      "key": "retry_count",
      "type": "number",
      "label": "Retry Count",
      "default": 3
    },
    {
      "key": "notify_on_save",
      "type": "boolean",
      "label": "Notify on Block Save",
      "default": true
    }
  ]
}
```

### 2. `plugin.py`
```python
from plugins.base import BasePlugin

class MyPlugin(BasePlugin):
    def register(self, app, data_engine, plugin_config, global_config):
        # Attach custom FastAPI routes, background workers, or hooks
        @app.get("/api/plugins/my-plugin/status")
        def get_status():
            return {"status": "online", "config": plugin_config}

    def on_block_save(self, date_str: str, block_index: int, entry: str, category_code: int):
        # Triggered whenever timeline blocks are saved
        pass

    def on_shutdown(self):
        # Cleanup tasks when server stops
        pass

# Export Plugin class or module-level register function
Plugin = MyPlugin
```

---

## Cross-Platform Configuration

All plugins in Project Mnemosyne are designed to run seamlessly on **Windows**, **macOS**, and **Linux**:
- Interactive setup wizard: `python setup.py` or `./run.sh setup` or `run.bat setup`.
- In-App Settings Modal: open **Settings ⚙️** in the web interface and click **Configure ⚙️** next to any plugin to adjust parameters in real-time.
