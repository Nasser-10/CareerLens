from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def compute_cv_hash(raw_text: str) -> str:
    normalized = " ".join((raw_text or "").split()).encode("utf-8", errors="ignore")
    return hashlib.sha256(normalized).hexdigest()[:16]


class Database:
    """Thread-safe parameterized SQLite persistence for CareerLens BFF."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    theme_pref TEXT NOT NULL DEFAULT 'dark',
                    glass_pref INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_key TEXT NOT NULL,
                    cv_hash TEXT NOT NULL DEFAULT '',
                    filename TEXT NOT NULL,
                    custom_title TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    target_position TEXT NOT NULL,
                    overall_score REAL NOT NULL DEFAULT 0,
                    skill_score REAL NOT NULL DEFAULT 0,
                    ats_score INTEGER NOT NULL DEFAULT 0,
                    career_level TEXT NOT NULL DEFAULT 'Junior',
                    skills_count INTEGER NOT NULL DEFAULT 0,
                    projects_count INTEGER NOT NULL DEFAULT 0,
                    jobs_count INTEGER NOT NULL DEFAULT 0,
                    stored_file_path TEXT NOT NULL DEFAULT '',
                    file_size INTEGER NOT NULL DEFAULT 0,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_analyses_owner_created
                    ON analyses(owner_key, created_at DESC);

                CREATE TABLE IF NOT EXISTS saved_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_key TEXT NOT NULL,
                    job_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    location TEXT NOT NULL,
                    source TEXT NOT NULL,
                    url TEXT NOT NULL,
                    match_score REAL,
                    status TEXT NOT NULL DEFAULT 'Saved',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(owner_key, job_id)
                );
                CREATE INDEX IF NOT EXISTS idx_saved_jobs_owner
                    ON saved_jobs(owner_key, updated_at DESC);

                CREATE TABLE IF NOT EXISTS interview_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_key TEXT NOT NULL,
                    analysis_id INTEGER,
                    target_position TEXT NOT NULL,
                    average_score REAL NOT NULL DEFAULT 0,
                    questions_count INTEGER NOT NULL DEFAULT 0,
                    results_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_interviews_owner
                    ON interview_sessions(owner_key, created_at DESC);
                """
            )
            self._migrate_columns(conn)

    def _migrate_columns(self, conn: sqlite3.Connection) -> None:
        """Safely add newer columns to pre-existing SQLite databases."""
        analysis_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(analyses)").fetchall()
        }
        migrations = [
            ("cv_hash", "TEXT NOT NULL DEFAULT ''"),
            ("custom_title", "TEXT NOT NULL DEFAULT ''"),
            ("notes", "TEXT NOT NULL DEFAULT ''"),
            ("skills_count", "INTEGER NOT NULL DEFAULT 0"),
            ("projects_count", "INTEGER NOT NULL DEFAULT 0"),
            ("jobs_count", "INTEGER NOT NULL DEFAULT 0"),
            ("stored_file_path", "TEXT NOT NULL DEFAULT ''"),
            ("file_size", "INTEGER NOT NULL DEFAULT 0"),
            ("updated_at", "TEXT NOT NULL DEFAULT ''"),
        ]
        for col, ddl in migrations:
            if col not in analysis_cols:
                conn.execute(f"ALTER TABLE analyses ADD COLUMN {col} {ddl}")

        interview_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(interview_sessions)").fetchall()
        }
        if "analysis_id" not in interview_cols:
            conn.execute("ALTER TABLE interview_sessions ADD COLUMN analysis_id INTEGER")

    # --- Users ---
    def create_user(self, email: str, full_name: str, password_hash: str) -> dict[str, Any]:
        now = _utc_now()
        norm_email = email.strip().lower()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (email, full_name, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (norm_email, full_name.strip(), password_hash, now),
            )
            user_id = cur.lastrowid
        return self.get_user_by_id(int(user_id))  # type: ignore[return-value]

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (email.strip().lower(),),
            ).fetchone()
        return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, email, full_name, theme_pref, glass_pref, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return dict(row) if row else None

    def update_user_preferences(self, user_id: int, theme: str, glass: bool) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE users SET theme_pref = ?, glass_pref = ? WHERE id = ?",
                (theme, 1 if glass else 0, user_id),
            )

    def migrate_guest_data(self, guest_owner_key: str, user_owner_key: str) -> None:
        """Preserve a guest's analyses, saved jobs, and interviews upon login/registration."""
        if not guest_owner_key or guest_owner_key == user_owner_key:
            return
        with self._connect() as conn:
            conn.execute(
                "UPDATE analyses SET owner_key = ? WHERE owner_key = ?",
                (user_owner_key, guest_owner_key),
            )
            conn.execute(
                "UPDATE interview_sessions SET owner_key = ? WHERE owner_key = ?",
                (user_owner_key, guest_owner_key),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO saved_jobs
                    (owner_key, job_id, title, company, location, source, url, match_score, status, notes, created_at, updated_at)
                SELECT ?, job_id, title, company, location, source, url, match_score, status, notes, created_at, updated_at
                FROM saved_jobs WHERE owner_key = ?
                """,
                (user_owner_key, guest_owner_key),
            )
            conn.execute("DELETE FROM saved_jobs WHERE owner_key = ?", (guest_owner_key,))

    # --- Saved CVs & Analyses ---
    def save_analysis(
        self,
        owner_key: str,
        filename: str,
        target_position: str,
        overall_score: float,
        skill_score: float,
        ats_score: int,
        career_level: str,
        payload: dict[str, Any],
        custom_title: str = "",
        notes: str = "",
        stored_file_path: str = "",
        file_size: int = 0,
    ) -> int:
        now = _utc_now()
        profile = payload.get("profile") or {}
        cv_hash = compute_cv_hash(str(profile.get("raw_text") or filename))
        skills_count = len(profile.get("skills") or [])
        projects_count = int(profile.get("projects_count") or len(profile.get("projects") or []))
        jobs_count = len(payload.get("jobs") or [])

        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO analyses
                    (owner_key, cv_hash, filename, custom_title, notes, target_position,
                     overall_score, skill_score, ats_score, career_level,
                     skills_count, projects_count, jobs_count, stored_file_path, file_size,
                     payload_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    owner_key,
                    cv_hash,
                    filename[:120],
                    (custom_title or filename)[:120],
                    notes[:1000],
                    target_position[:80],
                    float(overall_score),
                    float(skill_score),
                    int(ats_score),
                    career_level[:40],
                    skills_count,
                    projects_count,
                    jobs_count,
                    stored_file_path[:400],
                    max(0, int(file_size or 0)),
                    json.dumps(payload),
                    now,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def list_analyses(self, owner_key: str, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, cv_hash, filename, custom_title, notes, target_position,
                       overall_score, skill_score, ats_score, career_level,
                       skills_count, projects_count, jobs_count, stored_file_path, file_size,
                       created_at, updated_at
                FROM analyses
                WHERE owner_key = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (owner_key, limit),
            ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["has_uploaded_file"] = bool(item.pop("stored_file_path", ""))
            if not item.get("custom_title"):
                item["custom_title"] = item["filename"]
            if not item.get("updated_at"):
                item["updated_at"] = item["created_at"]
            results.append(item)
        return results

    def get_latest_analysis(self, owner_key: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id FROM analyses
                WHERE owner_key = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (owner_key,),
            ).fetchone()
        if not row:
            return None
        return self.get_analysis(owner_key, int(row["id"]))

    def get_analysis(self, owner_key: str, analysis_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, cv_hash, filename, custom_title, notes, target_position,
                       overall_score, skill_score, ats_score, career_level,
                       skills_count, projects_count, jobs_count, stored_file_path, file_size,
                       payload_json, created_at, updated_at
                FROM analyses
                WHERE id = ? AND owner_key = ?
                """,
                (analysis_id, owner_key),
            ).fetchone()
        if not row:
            return None
        data = dict(row)
        stored_path = data.pop("stored_file_path", "")
        data["has_uploaded_file"] = bool(stored_path)
        if not data.get("custom_title"):
            data["custom_title"] = data["filename"]
        data["payload"] = json.loads(data.pop("payload_json"))
        data["payload"]["analysis_id"] = data["id"]
        data["payload"]["custom_title"] = data["custom_title"]
        data["payload"]["notes"] = data["notes"]
        data["payload"]["has_uploaded_file"] = data["has_uploaded_file"]
        return data

    def get_analysis_file_info(self, owner_key: str, analysis_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, filename, stored_file_path, file_size
                FROM analyses
                WHERE id = ? AND owner_key = ?
                """,
                (analysis_id, owner_key),
            ).fetchone()
        return dict(row) if row else None

    def update_analysis_metadata(
        self,
        owner_key: str,
        analysis_id: int,
        custom_title: str | None = None,
        notes: str | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_analysis(owner_key, analysis_id)
        if not existing:
            return None
        new_title = (
            custom_title.strip()[:120]
            if custom_title is not None and custom_title.strip()
            else existing["custom_title"]
        )
        new_notes = notes.strip()[:1000] if notes is not None else existing["notes"]
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE analyses
                SET custom_title = ?, notes = ?, updated_at = ?
                WHERE id = ? AND owner_key = ?
                """,
                (new_title, new_notes, now, analysis_id, owner_key),
            )
        return self.get_analysis(owner_key, analysis_id)

    def update_analysis_jobs(
        self,
        owner_key: str,
        analysis_id: int,
        jobs: list[dict[str, Any]],
        jobs_warning: str | None = None,
        jobs_diagnostics: dict[str, Any] | None = None,
    ) -> bool:
        """Persist matched live job results into an existing saved CV analysis."""
        existing = self.get_analysis(owner_key, analysis_id)
        if not existing:
            return False
        payload = existing["payload"]
        safe_jobs = jobs[:30]
        payload["jobs"] = safe_jobs
        payload["jobs_warning"] = jobs_warning
        payload["jobs_diagnostics"] = jobs_diagnostics
        now = _utc_now()
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE analyses
                SET jobs_count = ?, payload_json = ?, updated_at = ?
                WHERE id = ? AND owner_key = ?
                """,
                (len(safe_jobs), json.dumps(payload), now, analysis_id, owner_key),
            )
            return cur.rowcount > 0

    def delete_analysis(self, owner_key: str, analysis_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM analyses WHERE id = ? AND owner_key = ?",
                (analysis_id, owner_key),
            )
            return cur.rowcount > 0

    # --- Saved Jobs ---
    def upsert_saved_job(
        self,
        owner_key: str,
        job_id: str,
        title: str,
        company: str,
        location: str,
        source: str,
        url: str,
        match_score: float | None,
        status: str = "Saved",
        notes: str = "",
    ) -> dict[str, Any]:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO saved_jobs
                    (owner_key, job_id, title, company, location, source, url, match_score, status, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(owner_key, job_id) DO UPDATE SET
                    status = excluded.status,
                    notes = excluded.notes,
                    match_score = COALESCE(excluded.match_score, saved_jobs.match_score),
                    updated_at = excluded.updated_at
                """,
                (
                    owner_key,
                    job_id[:260],
                    title[:180],
                    company[:140],
                    location[:140],
                    source[:60],
                    url[:1024],
                    match_score,
                    status,
                    notes[:1000],
                    now,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM saved_jobs WHERE owner_key = ? AND job_id = ?",
                (owner_key, job_id[:260]),
            ).fetchone()
        return dict(row) if row else {}

    def list_saved_jobs(self, owner_key: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, job_id, title, company, location, source, url, match_score, status, notes, created_at, updated_at
                FROM saved_jobs
                WHERE owner_key = ?
                ORDER BY updated_at DESC
                """,
                (owner_key,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_saved_job(self, owner_key: str, saved_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM saved_jobs WHERE id = ? AND owner_key = ?",
                (saved_id, owner_key),
            )
            return cur.rowcount > 0

    # --- Interviews ---
    def save_interview_session(
        self,
        owner_key: str,
        target_position: str,
        average_score: float,
        results: list[dict[str, Any]],
        analysis_id: int | None = None,
    ) -> int:
        now = _utc_now()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO interview_sessions
                    (owner_key, analysis_id, target_position, average_score, questions_count, results_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    owner_key,
                    analysis_id,
                    target_position[:80],
                    float(average_score),
                    len(results),
                    json.dumps(results),
                    now,
                ),
            )
            return int(cur.lastrowid)

    def list_interview_sessions(self, owner_key: str, limit: int = 15) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, analysis_id, target_position, average_score, questions_count, created_at
                FROM interview_sessions
                WHERE owner_key = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (owner_key, limit),
            ).fetchall()
        return [dict(row) for row in rows]
