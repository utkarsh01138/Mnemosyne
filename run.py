"""
Project Mnemosyne v2 Launcher
Starts FastAPI web server with configurable port for local and LAN/Tailscale access.
"""

import argparse
import os
import socket
import sys
import uvicorn

def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """Check if a TCP port is already occupied."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0

def find_available_port(start_port: int, max_attempts: int = 20) -> int:
    """Find the next open port starting from start_port."""
    for p in range(start_port, start_port + max_attempts):
        if not is_port_in_use(p):
            return p
    return start_port

def parse_args():
    parser = argparse.ArgumentParser(description="Run Project Mnemosyne v2 Web Server")
    parser.add_argument(
        "port_positional",
        nargs="?",
        type=int,
        default=None,
        help="Optional port number as first argument (e.g. 8050)"
    )
    parser.add_argument(
        "-p", "--port",
        type=int,
        default=None,
        help="Port to listen on (default: 8050 or $PORT env var)"
    )
    parser.add_argument(
        "-H", "--host",
        type=str,
        default="0.0.0.0",
        help="Host interface to bind to (default: 0.0.0.0 for LAN/Tailscale)"
    )
    parser.add_argument(
        "--no-auto-port",
        action="store_true",
        help="Do not auto-increment port if already in use"
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload on Python code edits (dev mode)"
    )
    parser.add_argument(
        "-o", "--open",
        action="store_true",
        help="Open default web browser automatically upon server startup"
    )
    parser.add_argument(
        "--desktop",
        action="store_true",
        help="Launch native desktop window via pywebview (falls back to --open if unavailable)"
    )
    return parser.parse_args()

if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(current_dir)

    args = parse_args()

    # Determine desired port priority: CLI flag > positional arg > $PORT env var > default 8050
    env_port = os.getenv("PORT")
    desired_port = args.port or args.port_positional or (int(env_port) if env_port and env_port.isdigit() else 8050)

    selected_port = desired_port
    if is_port_in_use(desired_port):
        if not args.no_auto_port:
            fallback = find_available_port(desired_port + 1)
            print(f"[!] Notice: Port {desired_port} is already in use by another service.")
            print(f"[!] Auto-switched to next open port: {fallback}")
            selected_port = fallback
        else:
            print(f"[!] Warning: Port {desired_port} is already in use.")

    if args.desktop:
        try:
            from desktop import launch_desktop
            launch_desktop(
                port=selected_port,
                host=args.host if args.host != "0.0.0.0" else "127.0.0.1",
                auto_port=not args.no_auto_port,
            )
            sys.exit(0)
        except ImportError:
            print("[!] Note: pywebview is not installed; falling back to browser mode (-o).")
            args.open = True

    print("=" * 64)
    print("  Project Mnemosyne v2 - Personal Time Tracking Engine")
    print(f"  Bound to:      {args.host}:{selected_port}")
    print(f"  Local Access:  http://localhost:{selected_port}")
    print(f"  LAN/Tailscale: http://<HAL-IP>:{selected_port}")
    if args.desktop:
        try:
            from desktop import launch_desktop
            launch_desktop(
                port=selected_port,
                host=args.host if args.host != "0.0.0.0" else "127.0.0.1",
                auto_port=not args.no_auto_port,
            )
            sys.exit(0)
        except ImportError:
            print("[!] Note: pywebview is not installed; falling back to browser mode (-o).")
            args.open = True

    print("=" * 64)

    if args.open:
        import threading
        import time
        import webbrowser

        def _open_browser_tab(target_url: str):
            time.sleep(0.8)
            try:
                webbrowser.open(target_url)
            except Exception as e:
                print(f"[!] Note: Could not auto-open browser: {e}")

        browser_url = f"http://localhost:{selected_port}"
        threading.Thread(target=_open_browser_tab, args=(browser_url,), daemon=True).start()

    if args.reload:
        uvicorn.run(
            "app:app",
            host=args.host,
            port=selected_port,
            reload=True,
            reload_excludes=["*.csv", "*.png", "*.tmp", "*.tmp.png", "*.log"]
        )
    else:
        uvicorn.run(
            "app:app",
            host=args.host,
            port=selected_port,
            reload=False
        )
