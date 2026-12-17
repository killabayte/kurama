#!/usr/bin/env python3
"""Locate the CLI even when Claude Code follows a skill symlink."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from musubi.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
