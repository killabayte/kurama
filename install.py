#!/usr/bin/env python3
"""Install Kurama from a trusted checkout. Never replace unrelated commands."""
import argparse
import os
from pathlib import Path
import shlex
import sys

ROOT = Path(__file__).resolve().parent


def cli_command(link, uninstall):
    # The wrapper keeps the caller's working directory and forwards the exact arguments.
    body = ("#!/bin/sh\nexec " + shlex.quote(sys.executable) + " "
            + shlex.quote(str(ROOT/"kurama.py")) + ' "$@"\n').encode()
    if link.is_symlink() or (link.exists() and
                             (not link.is_file() or link.read_bytes() != body)):
        raise ValueError(f"{link} belongs to another installation. Left untouched.")
    if uninstall:
        if link.exists():
            link.unlink()
        return
    if not link.exists():
        link.parent.mkdir(parents=True, exist_ok=True)
        with link.open("xb") as wrapper:
            wrapper.write(body)
            wrapper.flush()
            os.fchmod(wrapper.fileno(), 0o755)
    print(f"Run kurama from a shell with {link.parent} on PATH.")


def skill_link(link, target, uninstall):
    if link.is_symlink() and link.resolve() == target:
        if uninstall:
            link.unlink()
            return
    elif link.exists() or link.is_symlink():
        raise ValueError(f"{link} belongs to another installation. Left untouched.")
    elif uninstall:
        return
    else:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target, target_is_directory=True)
    print(f"{link} -> {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uninstall", action="store_true", help="remove the selected command")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--cli", action="store_true", help="manage ~/.local/bin/kurama only")
    mode.add_argument("--legacy", action="store_true", help="manage the /murakumo alias only")
    args = parser.parse_args()
    try:
        if args.cli:
            cli_command(Path.home()/".local/bin/kurama", args.uninstall)
        else:
            name = "murakumo" if args.legacy else "kurama"
            config = Path(os.getenv("CLAUDE_CONFIG_DIR", "~/.claude")).expanduser()
            skill_link(config/"skills"/name, ROOT/"skills"/name, args.uninstall)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
