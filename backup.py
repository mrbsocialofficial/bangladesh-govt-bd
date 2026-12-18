#!/usr/bin/env python3
"""Create and restore SQLite backups for JitunBD."""

import argparse
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def backup(database, destination):
    database = Path(database)
    destination = Path(destination)
    if not database.exists():
        raise FileNotFoundError(database)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(destination)

    source = sqlite3.connect(database)
    target = sqlite3.connect(destination)
    source.backup(target)
    source.close()
    target.close()
    print(destination)


def restore(database, source):
    database = Path(database)
    source = Path(source)
    if not source.exists():
        raise FileNotFoundError(source)
    database.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, database)
    print(database)


def main():
    parser = argparse.ArgumentParser(description="JitunBD SQLite backup tool")
    subparsers = parser.add_subparsers(dest="action", required=True)

    backup_parser = subparsers.add_parser("backup")
    backup_parser.add_argument("database")
    backup_parser.add_argument("-o", "--output")

    restore_parser = subparsers.add_parser("restore")
    restore_parser.add_argument("database")
    restore_parser.add_argument("source")

    args = parser.parse_args()
    if args.action == "backup":
        output = args.output or f"jitunbd-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.sqlite3"
        backup(args.database, output)
    else:
        restore(args.database, args.source)


if __name__ == "__main__":
    main()
