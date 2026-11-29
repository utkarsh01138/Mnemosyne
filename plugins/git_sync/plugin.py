"""
Git Repository Auto-Sync Plugin for Project Mnemosyne.
Provides debounced background commits and pushes to Git remotes across Windows, macOS, and Linux.
"""
import os
import sys
import shutil
import asyncio
import datetime
import subprocess
from typing import Dict, Any, Optional, Tuple
from fastapi import FastAPI
from plugins.base import BasePlugin


class GitSyncPlugin(BasePlugin):
    id = "git_sync"
    name = "Git Repository Auto-Sync"
    version = "1.0.0"
    description = "Debounced background worker that commits time tracking logs and pushes to your remote Git repository."
    author = "Utkarsh"
    default_enabled = False
    configurable = True

    def __init__(self, manifest: Optional[Dict[str, Any]] = None):
        super().__init__(manifest)
        self.repo_dir: str = ""
        self.remote: str = "origin"
        self.branch: str = "main"
        self.debounce_seconds: float = 5.0
        self.auto_push: bool = True
        self.git_bin: Optional[str] = None
        self.is_git_repo: bool = False
        
        self.status: str = "disabled"
        self.last_sync_time: Optional[str] = None
        self.last_error: Optional[str] = None
        self._timer_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()

    def register(self, app: FastAPI, data_engine: Any, plugin_config: Dict[str, Any], global_config: Dict[str, Any]) -> None:
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        data_dir = getattr(data_engine, "data_dir", os.path.join(base_dir, "data"))

        # Default to decoupled private user data repository (data/) if it's a git repo
        configured_dir = str(plugin_config.get("repo_dir", "")).strip()
        if configured_dir:
            cand = configured_dir if os.path.isabs(configured_dir) else os.path.abspath(os.path.join(base_dir, configured_dir))
            if os.path.isdir(cand):
                self.repo_dir = cand
            else:
                self.repo_dir = os.path.abspath(data_dir) if os.path.isdir(os.path.join(data_dir, ".git")) else base_dir
        elif os.path.isdir(os.path.join(data_dir, ".git")):
            self.repo_dir = os.path.abspath(data_dir)
        else:
            self.repo_dir = base_dir
        
        # Load user settings from plugin_config
        self.remote = str(plugin_config.get("remote", "origin")).strip() or "origin"
        self.branch = str(plugin_config.get("branch", "main")).strip() or "main"
        try:
            self.debounce_seconds = float(plugin_config.get("debounce_seconds", 5.0))
        except (ValueError, TypeError):
            self.debounce_seconds = 5.0
        self.auto_push = bool(plugin_config.get("auto_push", True))

        # Check cross-platform Git binary availability
        self.git_bin = shutil.which("git")
        if not self.git_bin:
            self.status = "not_installed"
            self.last_error = "Git executable not found in system PATH."
            print("[GitSync] Warning: git executable not found. Git sync will remain inactive.")
            self._register_routes(app)
            return

        # Check whether repo_dir is inside a git working tree
        try:
            chk = subprocess.run(
                [self.git_bin, "rev-parse", "--is-inside-work-tree"],
                cwd=self.repo_dir,
                capture_output=True,
                text=True,
                timeout=5
            )
            self.is_git_repo = (chk.returncode == 0 and "true" in chk.stdout.lower())
        except Exception:
            self.is_git_repo = False

        if not self.is_git_repo:
            self.status = "not_a_repo"
            self.last_error = "Project directory is not a Git repository."
            print(f"[GitSync] Info: {self.repo_dir} is not a git repository.")
        else:
            self.status = "idle"
            print(f"[GitSync] Initialized (remote: {self.remote}, branch: {self.branch}, debounce: {self.debounce_seconds}s)")

        self._register_routes(app)

    def on_settings_update(self, new_config: Dict[str, Any]) -> None:
        """Update worker configuration dynamically without restarting."""
        if "repo_dir" in new_config and new_config["repo_dir"]:
            cand = str(new_config["repo_dir"]).strip()
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            norm_cand = cand if os.path.isabs(cand) else os.path.abspath(os.path.join(base_dir, cand))
            if os.path.isdir(norm_cand):
                self.repo_dir = norm_cand
                if self.git_bin:
                    try:
                        chk = subprocess.run(
                            [self.git_bin, "rev-parse", "--is-inside-work-tree"],
                            cwd=self.repo_dir,
                            capture_output=True,
                            text=True,
                            timeout=5
                        )
                        self.is_git_repo = (chk.returncode == 0 and "true" in chk.stdout.lower())
                    except Exception:
                        self.is_git_repo = False
        if "remote" in new_config and new_config["remote"]:
            self.remote = str(new_config["remote"]).strip()
        if "branch" in new_config and new_config["branch"]:
            self.branch = str(new_config["branch"]).strip()
        if "debounce_seconds" in new_config:
            try:
                self.debounce_seconds = float(new_config["debounce_seconds"])
            except (ValueError, TypeError):
                pass
        if "auto_push" in new_config:
            self.auto_push = bool(new_config["auto_push"])
        print(f"[GitSync] Updated settings in memory (remote: {self.remote}, branch: {self.branch}, debounce: {self.debounce_seconds}s, auto_push: {self.auto_push})")

    def _register_routes(self, app: FastAPI) -> None:
        @app.get("/api/git/status")
        @app.get("/api/plugins/git/status")
        def get_status_endpoint():
            return {
                "enabled": True,
                "status": self.status,
                "last_sync_time": self.last_sync_time,
                "last_error": self.last_error,
                "remote": self.remote,
                "branch": self.branch,
                "is_git_repo": self.is_git_repo
            }

        @app.post("/api/git/sync")
        @app.post("/api/plugins/git/sync")
        async def trigger_sync_endpoint():
            if not self.git_bin:
                return {"enabled": True, "status": "not_installed", "error": "Git not installed on host"}
            if not self.is_git_repo:
                return {"enabled": True, "status": "not_a_repo", "error": "Not a Git repository"}
            
            success, err = await self.execute_sync_now()
            return {
                "enabled": True,
                "status": self.status,
                "success": success,
                "last_sync_time": self.last_sync_time,
                "last_error": self.last_error
            }

    def on_block_save(self, date_str: str, block_index: int, entry: str, category_code: int) -> None:
        """Trigger debounced auto-sync whenever a time block is saved."""
        if not self.git_bin or not self.is_git_repo:
            return
        self.schedule_sync()

    def schedule_sync(self) -> None:
        if not self.git_bin or not self.is_git_repo:
            return
        self.status = "pending"
        try:
            loop = asyncio.get_running_loop()
            if self._timer_task and not self._timer_task.done():
                self._timer_task.cancel()
            self._timer_task = loop.create_task(self._debounced_wait_and_sync())
        except RuntimeError:
            pass

    async def _debounced_wait_and_sync(self) -> None:
        try:
            await asyncio.sleep(self.debounce_seconds)
            await self.execute_sync_now()
        except asyncio.CancelledError:
            pass

    async def execute_sync_now(self) -> Tuple[bool, Optional[str]]:
        if not self.git_bin or not self.is_git_repo:
            return False, "Git unavailable or not a repository"

        async with self._lock:
            self.status = "syncing"
            success, err_msg = await asyncio.to_thread(self._sync_git_worker)
            if success:
                self.status = "synced"
                self.last_sync_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.last_error = None
            else:
                self.status = "error"
                self.last_error = err_msg or "Git sync error"
            return success, err_msg

    def _sync_git_worker(self) -> Tuple[bool, Optional[str]]:
        try:
            # 1. Stage modified tracked and untracked changes
            r_add = subprocess.run(
                [self.git_bin, "add", "-A"],
                cwd=self.repo_dir,
                capture_output=True,
                text=True,
                timeout=20
            )
            if r_add.returncode != 0:
                return False, f"Git add error: {r_add.stderr.strip() or r_add.stdout.strip()}"

            # 2. Check for staged changes
            r_diff = subprocess.run(
                [self.git_bin, "diff", "--cached", "--quiet"],
                cwd=self.repo_dir,
                timeout=10
            )
            if r_diff.returncode == 0:
                # Nothing new to commit, check if local commits exist that need pushing
                r_status = subprocess.run(
                    [self.git_bin, "status", "-sb"],
                    cwd=self.repo_dir,
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if "ahead" not in r_status.stdout:
                    return True, None
            else:
                # 3. Commit staged changes
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                commit_msg = f"Auto-save: {timestamp}"
                r_commit = subprocess.run(
                    [self.git_bin, "commit", "-m", commit_msg],
                    cwd=self.repo_dir,
                    capture_output=True,
                    text=True,
                    timeout=20
                )
                if r_commit.returncode != 0:
                    return False, f"Git commit error: {r_commit.stderr.strip() or r_commit.stdout.strip()}"

            # 4. Check if remote exists before pushing
            if self.auto_push:
                r_remote = subprocess.run(
                    [self.git_bin, "remote"],
                    cwd=self.repo_dir,
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if self.remote in r_remote.stdout.split():
                    # Push to configured remote and branch
                    git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
                    r_push = subprocess.run(
                        [self.git_bin, "push", self.remote, self.branch],
                        cwd=self.repo_dir,
                        capture_output=True,
                        text=True,
                        env=git_env,
                        timeout=30
                    )
                    if r_push.returncode != 0:
                        err_text = r_push.stderr.strip() or r_push.stdout.strip()
                        return False, f"Git push error: {err_text}"

            return True, None

        except subprocess.TimeoutExpired:
            return False, "Git operation timed out (30s limit exceeded)"
        except Exception as e:
            return False, f"Sync exception: {str(e)}"

    def on_shutdown(self) -> None:
        """Cancel background timer tasks cleanly on termination."""
        if self._timer_task and not self._timer_task.done():
            self._timer_task.cancel()


# Export Plugin class for PluginManager
Plugin = GitSyncPlugin

