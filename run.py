"""
Project Mnemosyne v2 Launcher
Starts FastAPI web server on 0.0.0.0:8000 for local and LAN/Tailscale access.
"""

import os
import sys
import uvicorn

if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(current_dir)
    print("=" * 60)
    print("  Project Mnemosyne v2 - Personal Time Tracking Engine")
    print("  Host: 0.0.0.0:8000")
    print("  Local Access: http://localhost:8000")
    print("  LAN/Tailscale: http://<HAL-IP>:8000")
    print("=" * 60)
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
