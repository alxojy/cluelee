"""py2app config: run via `make app`."""

import sys
import tempfile
import zlib
from pathlib import Path

from setuptools import setup

sys.setrecursionlimit(20000)  # modulegraph recurses deeply on litellm and numpy

if not hasattr(zlib, "__file__"):
    # uv's standalone Python compiles zlib in, but py2app copies `zlib.__file__` into the bundle.
    placeholder = Path(tempfile.mkdtemp()) / "zlib-builtin.txt"
    placeholder.write_text("zlib is built into this Python\n")
    zlib.__file__ = str(placeholder)

PLIST = {
    "CFBundleName": "Cluelee",
    "CFBundleDisplayName": "Cluelee",
    "CFBundleIdentifier": "com.cluelee.app",
    "CFBundleShortVersionString": "0.1.0",
    "CFBundleVersion": "0.1.0",
    "LSUIElement": True,  # accessory app: no Dock icon, no menu bar
    "LSMinimumSystemVersion": "14.0",
    "NSMicrophoneUsageDescription": (
        "Cluelee transcribes your microphone so it knows what you said."
    ),
    "NSScreenCaptureUsageDescription": (
        "Cluelee captures other participants' audio and your screen as context for answers."
    ),
    "NSHighResolutionCapable": True,
}

setup(
    name="Cluelee",
    app=["launcher.py"],
    options={
        "py2app": {
            "plist": PLIST,
            "packages": ["cluelee"],
            "includes": ["objc", "AppKit", "Foundation", "Quartz", "WebKit"],
            "argv_emulation": False,
        }
    },
)
