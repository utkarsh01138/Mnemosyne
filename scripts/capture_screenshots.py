#!/usr/bin/env python3
"""
Capture 1920x1200 layout screenshots of Mnemosyne across all panes
using headless Chromium. Output is saved under docs/screenshots/<label>/
(which is .gitignored).
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT_BASE = os.path.join(ROOT_DIR, "docs", "screenshots")

PANES = [
    ("01_matrix", "pane-weekly"),
    ("02_breakdown", "pane-stats"),
    ("03_last_week", "pane-lastweek"),
    ("04_yaag", "pane-yaag"),
    ("05_sleep_lab", "pane-sleep-lab"),
    ("06_timetable", "pane-timetable"),
    ("07_heatmap", "pane-heatmap"),
    ("08_month", "pane-month"),
]


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def find_chromium() -> str:
    for candidate in ("chromium", "chromium-browser", "google-chrome"):
        path = shutil.which(candidate)
        if path:
            return path
    raise RuntimeError("No Chromium/Chrome binary found on PATH.")


def wait_for_server(base_url: str, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/api/plugins", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise TimeoutError(f"Server at {base_url} did not become ready within {timeout}s")


def capture(label: str, date_str: str, base_url: str | None = None) -> str:
    chromium = find_chromium()
    out_dir = os.path.join(DEFAULT_OUT_BASE, label)
    os.makedirs(out_dir, exist_ok=True)

    server_proc = None
    if not base_url:
        port = find_free_port()
        base_url = f"http://127.0.0.1:{port}"
        py_bin = os.path.join(ROOT_DIR, "venv", "bin", "python")
        if not os.path.isfile(py_bin):
            py_bin = sys.executable
        server_proc = subprocess.Popen(
            [py_bin, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
            cwd=ROOT_DIR,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_for_server(base_url)

    try:
        for name, pane_id in PANES:
            url = f"{base_url}/?date={date_str}&pane={pane_id}"
            out_path = os.path.join(out_dir, f"{name}.png")
            cmd = [
                chromium,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--window-size=1920,1200",
                "--virtual-time-budget=3500",
                f"--screenshot={out_path}",
                url,
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"Captured {out_path}")
    finally:
        if server_proc is not None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server_proc.kill()

    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture 1920x1200 Mnemosyne layout screenshots.")
    parser.add_argument("--label", default=time.strftime("snap_%Y%m%d_%H%M%S"), help="Subfolder name under docs/screenshots/")
    parser.add_argument("--date", default="2026-12-07", help="Target date YYYY-MM-DD")
    parser.add_argument("--url", default=None, help="Existing running server URL (optional)")
    args = parser.parse_args()

    out_dir = capture(args.label, args.date, args.url)
    print(f"Done. Screenshots saved to: {out_dir}")


if __name__ == "__main__":
    main()
