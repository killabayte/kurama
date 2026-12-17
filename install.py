#!/usr/bin/env python3
"""Manage a Claude Code link without overwriting any existing skill."""
import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    target = Path(__file__).resolve().parent / "skills/murakumo"
    link = Path(os.getenv("CLAUDE_CONFIG_DIR", "~/.claude")).expanduser() / "skills/murakumo"
    if link.is_symlink() and link.resolve() == target:
        if args.uninstall:
            link.unlink()
            print(f"Removed {link}")
            return
    elif link.exists() or link.is_symlink():
        parser.error(f"{link} belongs to another installation. Left untouched.")
    elif args.uninstall:
        print("Murakumo is not installed from this checkout.")
        return
    else:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target, target_is_directory=True)
    print(f"{link} -> {target}")


if __name__ == "__main__":
    main()
