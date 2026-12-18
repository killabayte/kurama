#!/usr/bin/env python3
"""Link a Kurama skill or command from this checkout."""
import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uninstall", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--cli", action="store_true", help="manage ~/.local/bin/kurama")
    mode.add_argument("--legacy", action="store_true", help="manage /murakumo")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if args.cli:
        link, target = Path.home()/".local/bin/kurama", root/"kurama.py"
    else:
        name = "murakumo" if args.legacy else "kurama"
        config = Path(os.getenv("CLAUDE_CONFIG_DIR", "~/.claude")).expanduser()
        link, target = config/"skills"/name, root/"skills"/name
    if link.is_symlink() and link.resolve() == target:
        if args.uninstall:
            link.unlink()
    elif link.is_symlink() or link.exists():
        parser.error(f"{link} belongs to another installation. Left untouched.")
    elif not args.uninstall:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target, target_is_directory=target.is_dir())
    if not args.uninstall:
        print(f"{link} -> {target}")


if __name__ == "__main__":
    main()
