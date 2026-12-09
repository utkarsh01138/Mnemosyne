"""
Project Mnemosyne / Nemo — Native Desktop Window Wrapper
Launches the FastAPI server in-process and opens a persistent pywebview window.
"""

import argparse
import os
import sys
import threading
import time
import uvicorn

from app import DATA_DIR, app as fastapi_app
from run import find_available_port, is_port_in_use


def wait_for_server(host: str, port: int, timeout: float = 10.0) -> bool:
    """Poll until the local Uvicorn socket accepts connections."""
    check_host = "127.0.0.1" if host == "0.0.0.0" else host
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_port_in_use(port, check_host):
            return True
        time.sleep(0.05)
    return False


def launch_desktop(port: int = 8050, host: str = "127.0.0.1", auto_port: bool = True) -> None:
    """Start Uvicorn in a background thread and run pywebview on the main thread."""
    try:
        import webview
    except ImportError:
        print(
            "[!] pywebview is not installed. Install desktop dependencies with:\n"
            "    pip install -r requirements-desktop.txt",
            file=sys.stderr,
        )
        raise

    selected_port = port
    if is_port_in_use(selected_port) and auto_port:
        selected_port = find_available_port(selected_port + 1)

    config = uvicorn.Config(
        fastapi_app,
        host=host,
        port=selected_port,
        log_level="warning",
    )
    server = uvicorn.Server(config)

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    if not wait_for_server(host, selected_port, timeout=10.0):
        server.should_exit = True
        raise RuntimeError(f"Failed to start local server on {host}:{selected_port}")

    storage_dir = os.path.join(DATA_DIR, "webview_storage")
    os.makedirs(storage_dir, exist_ok=True)

    url = f"http://127.0.0.1:{selected_port}"
    webview.create_window(
        "Nemo · Project Mnemosyne",
        url,
        width=1380,
        height=880,
        min_size=(960, 640),
    )

    try:
        webview.start(private_mode=False, storage_path=storage_dir)
    finally:
        server.should_exit = True
        server_thread.join(timeout=3.0)


def parse_args():
    parser = argparse.ArgumentParser(description="Launch Nemo · Project Mnemosyne Desktop App")
    parser.add_argument("-p", "--port", type=int, default=8050, help="Port to listen on (default: 8050)")
    parser.add_argument("--lan", action="store_true", help="Bind to 0.0.0.0 for LAN/Tailscale access")
    parser.add_argument("--no-auto-port", action="store_true", help="Do not auto-increment port if in use")
    return parser.parse_args()


if __name__ == "__main__":
    if not getattr(sys, "frozen", False):
        os.chdir(os.path.dirname(os.path.abspath(__file__)))
    args = parse_args()
    bind_host = "0.0.0.0" if args.lan else "127.0.0.1"
    launch_desktop(port=args.port, host=bind_host, auto_port=not args.no_auto_port)
