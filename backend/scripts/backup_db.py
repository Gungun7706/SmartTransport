"""
SmartTransport Phase 4 — Database Backup and Snapshot Utility.

Supports:
- Local SQLite: atomic online backup snapshot (`sqlite3.backup` / `VACUUM INTO`)
- Production PostgreSQL: automated `pg_dump` invocation
- Automatic retention policy: keeps recent N snapshots, rotates old backups
"""

import os
import shutil
import sqlite3
import subprocess
import logging
from datetime import datetime, timezone
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("smarttransport.backup")

BACKEND_DIR = Path(__file__).resolve().parent.parent
BACKUP_DIR = BACKEND_DIR / "backups"
MAX_RETAINED_BACKUPS = 7


def backup_sqlite(db_file: Path) -> Path | None:
    if not db_file.exists():
        logger.error("Source database file not found: %s", db_file)
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest_file = BACKUP_DIR / f"smarttransport_backup_{timestamp}.db"

    logger.info("Starting SQLite atomic backup: %s → %s", db_file, dest_file)
    try:
        source_conn = sqlite3.connect(str(db_file))
        dest_conn = sqlite3.connect(str(dest_file))
        with dest_conn:
            source_conn.backup(dest_conn)
        source_conn.close()
        dest_conn.close()

        size_kb = dest_file.stat().st_size / 1024
        logger.info("Backup completed successfully! Size: %.1f KB", size_kb)
        _rotate_backups()
        return dest_file
    except Exception as exc:
        logger.error("SQLite backup failed: %s", exc)
        return None


def backup_postgres(database_url: str) -> Path | None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest_file = BACKUP_DIR / f"smarttransport_pg_dump_{timestamp}.sql.gz"

    logger.info("Starting PostgreSQL pg_dump backup to %s", dest_file)
    try:
        cmd = f"pg_dump {database_url} | gzip > {dest_file}"
        subprocess.run(cmd, shell=True, check=True)
        size_kb = dest_file.stat().st_size / 1024
        logger.info("PostgreSQL backup completed successfully! Size: %.1f KB", size_kb)
        _rotate_backups()
        return dest_file
    except Exception as exc:
        logger.error("PostgreSQL backup failed: %s", exc)
        return None


def _rotate_backups():
    """Remove older backups exceeding MAX_RETAINED_BACKUPS."""
    backups = sorted(
        BACKUP_DIR.glob("smarttransport_*"),
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )
    if len(backups) > MAX_RETAINED_BACKUPS:
        for old_file in backups[MAX_RETAINED_BACKUPS:]:
            try:
                old_file.unlink()
                logger.info("Rotated out old backup: %s", old_file.name)
            except Exception as e:
                logger.warning("Could not delete %s: %s", old_file, e)


def main():
    db_path = BACKEND_DIR / "smarttransport.db"
    backup_sqlite(db_path)


if __name__ == "__main__":
    main()
