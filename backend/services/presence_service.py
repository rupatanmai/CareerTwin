"""
Feature: Live Users Presence & Activity Tracking Service.
Manages multi-tab session tracking, server-side timestamps, configurable
online/away/offline timeouts, real learning activity tracking, and privacy controls.
"""

from datetime import datetime, timedelta, timezone
import hashlib

from config import Config
from database.db import get_db_connection


class PresenceService:
    """Real-time student presence, activity tracking, and privacy manager."""

    ACTIVITY_LABELS = {
        "dashboard": "Viewing Behaviour Hub",
        "routine": "Working on Adaptive Routine",
        "missions": "Completing Daily Missions",
        "consistency": "Tracking Study Consistency",
        "assessments": "Taking a Practical Assessment",
        "weaknesses": "Reviewing Weak Topics",
        "retention": "Reviewing Retention Topics",
        "companion": "Using AI Learning Companion",
        "career": "Working on Career Roadmap",
        "setup": "Updating Student Setup",
        "live_users": "Viewing Live Users",
    }

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _fmt_dt(dt: datetime) -> str:
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _parse_dt(value) -> datetime | None:
        if not value:
            return None
        if isinstance(value, datetime):
            return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        text = str(value).strip()
        try:
            iso = text.replace("Z", "+00:00")
            parsed = datetime.fromisoformat(iso)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
        cleaned = text.replace("T", " ").replace("Z", "")
        for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(cleaned[:26], fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        return None

    @staticmethod
    def _public_id(student_id: int) -> str:
        """Opaque non-enumerable public identifier for Live Users cards."""
        digest = hashlib.sha256(
            f"{Config.SECRET_KEY}:{student_id}".encode("utf-8")
        ).hexdigest()[:10]
        return f"learner_{digest}"

    def _sanitize_activity(self, module: str | None, activity: str | None) -> tuple[str, str]:
        mod = (module or "dashboard").strip().lower()
        if mod not in self.ACTIVITY_LABELS:
            mod = "dashboard"
        label = (activity or "").strip()
        if not label or len(label) > 80:
            label = self.ACTIVITY_LABELS[mod]
        return mod, label

    def ensure_presence_row(self, student_id: int):
        """Ensure a user_presence row exists for a student."""
        db = get_db_connection()
        db.execute(
            """
            INSERT OR IGNORE INTO user_presence (student_id)
            VALUES (?)
            """,
            (student_id,),
        )

    def heartbeat(
        self,
        student_id: int,
        session_token_id: str,
        tab_id: str = "default",
        socket_id: str | None = None,
        module: str | None = None,
        activity: str | None = None,
    ) -> dict:
        """Record an active heartbeat for a student's browser tab using server UTC time."""
        db = get_db_connection()
        now_str = self._fmt_dt(self._utc_now())
        clean_tab = (tab_id or "default")[:64]

        self.ensure_presence_row(student_id)

        db.execute(
            """
            INSERT INTO user_sessions (
                session_token_id, tab_id, student_id, socket_id,
                is_active, connected_at, last_seen_at, disconnected_at
            )
            VALUES (?, ?, ?, ?, 1, ?, ?, NULL)
            ON CONFLICT(session_token_id, tab_id) DO UPDATE SET
                is_active = 1,
                socket_id = COALESCE(excluded.socket_id, user_sessions.socket_id),
                last_seen_at = excluded.last_seen_at,
                disconnected_at = NULL
            """,
            (session_token_id, clean_tab, student_id, socket_id, now_str, now_str),
        )

        if module is not None or activity is not None:
            mod, label = self._sanitize_activity(module, activity)
            db.execute(
                """
                UPDATE user_presence
                SET current_activity = ?,
                    activity_module = ?,
                    last_active_at = ?,
                    updated_at = ?
                WHERE student_id = ?
                """,
                (label, mod, now_str, now_str, student_id),
            )
        else:
            db.execute(
                """
                UPDATE user_presence
                SET last_active_at = ?,
                    updated_at = ?
                WHERE student_id = ?
                """,
                (now_str, now_str, student_id),
            )

        db.commit()
        return {"success": True, "server_time": now_str}

    def update_activity(
        self,
        student_id: int,
        session_token_id: str,
        tab_id: str,
        module: str,
        activity: str | None = None,
    ) -> dict:
        """Update the student's current learning activity and refresh heartbeat."""
        return self.heartbeat(
            student_id=student_id,
            session_token_id=session_token_id,
            tab_id=tab_id,
            module=module,
            activity=activity,
        )

    def mark_offline(
        self,
        student_id: int,
        session_token_id: str,
        tab_id: str | None = None,
        socket_id: str | None = None,
        all_tabs: bool = False,
    ) -> dict:
        """
        Mark a specific tab (or socket) offline, or all active sessions when all_tabs=True.
        If the student still has other active tabs open, they remain online.
        """
        db = get_db_connection()
        now_str = self._fmt_dt(self._utc_now())

        if all_tabs:
            db.execute(
                """
                UPDATE user_sessions
                SET is_active = 0, disconnected_at = ?
                WHERE student_id = ? AND is_active = 1
                """,
                (now_str, student_id),
            )
        elif socket_id:
            db.execute(
                """
                UPDATE user_sessions
                SET is_active = 0, disconnected_at = ?
                WHERE student_id = ? AND socket_id = ? AND is_active = 1
                """,
                (now_str, student_id, socket_id),
            )
        elif tab_id:
            db.execute(
                """
                UPDATE user_sessions
                SET is_active = 0, disconnected_at = ?
                WHERE student_id = ? AND session_token_id = ? AND tab_id = ? AND is_active = 1
                """,
                (now_str, student_id, session_token_id, tab_id[:64]),
            )
        else:
            db.execute(
                """
                UPDATE user_sessions
                SET is_active = 0, disconnected_at = ?
                WHERE student_id = ? AND session_token_id = ? AND is_active = 1
                """,
                (now_str, student_id, session_token_id),
            )

        db.commit()
        return {"success": True, "server_time": now_str}

    def mark_socket_disconnected(self, socket_id: str) -> bool:
        """Clean up session row when a Socket.IO connection drops."""
        if not socket_id:
            return False
        db = get_db_connection()
        now_str = self._fmt_dt(self._utc_now())
        res = db.execute(
            """
            UPDATE user_sessions
            SET is_active = 0, disconnected_at = ?
            WHERE socket_id = ? AND is_active = 1
            """,
            (now_str, socket_id),
        )
        db.commit()
        return res.rowcount > 0

    def expire_stale_sessions(self):
        """Expire sessions whose last_seen_at exceeded PRESENCE_AWAY_TIMEOUT_SEC."""
        db = get_db_connection()
        cutoff = self._fmt_dt(
            self._utc_now() - timedelta(seconds=Config.PRESENCE_AWAY_TIMEOUT_SEC)
        )
        db.execute(
            """
            UPDATE user_sessions
            SET is_active = 0,
                disconnected_at = COALESCE(disconnected_at, last_seen_at)
            WHERE is_active = 1 AND last_seen_at < ?
            """,
            (cutoff,),
        )
        db.commit()

    def get_privacy(self, student_id: int) -> dict:
        """Return the authenticated student's own visibility preferences."""
        db = get_db_connection()
        self.ensure_presence_row(student_id)
        db.commit()
        row = db.execute(
            """
            SELECT show_online_status, show_current_activity
            FROM user_presence
            WHERE student_id = ?
            """,
            (student_id,),
        ).fetchone()
        return {
            "show_online_status": bool(row["show_online_status"]) if row else True,
            "show_current_activity": bool(row["show_current_activity"]) if row else True,
        }

    def update_privacy(
        self,
        student_id: int,
        show_online_status: bool | None = None,
        show_current_activity: bool | None = None,
    ) -> dict:
        """Update privacy toggles for the authenticated student."""
        db = get_db_connection()
        self.ensure_presence_row(student_id)
        current = self.get_privacy(student_id)

        new_online = (
            current["show_online_status"]
            if show_online_status is None
            else bool(show_online_status)
        )
        new_activity = (
            current["show_current_activity"]
            if show_current_activity is None
            else bool(show_current_activity)
        )

        db.execute(
            """
            UPDATE user_presence
            SET show_online_status = ?,
                show_current_activity = ?,
                updated_at = ?
            WHERE student_id = ?
            """,
            (
                1 if new_online else 0,
                1 if new_activity else 0,
                self._fmt_dt(self._utc_now()),
                student_id,
            ),
        )
        db.commit()
        return {
            "success": True,
            "show_online_status": new_online,
            "show_current_activity": new_activity,
        }

    def get_live_users_snapshot(self, viewer_student_id: int | None) -> dict:
        """
        Build the Live Users snapshot from real SQLite records.
        When viewer_student_id is None (public visitor before login),
        only permitted public fields are returned and hidden users are excluded.
        """
        self.expire_stale_sessions()
        db = get_db_connection()

        now = self._utc_now()
        today_utc = now.date().isoformat()
        online_cutoff = now - timedelta(seconds=Config.PRESENCE_ONLINE_TIMEOUT_SEC)
        away_cutoff = now - timedelta(seconds=Config.PRESENCE_AWAY_TIMEOUT_SEC)
        recent_cutoff = now - timedelta(minutes=30)

        rows = db.execute(
            """
            SELECT
                s.id AS student_id,
                s.name AS display_name,
                s.avatar_url,
                up.current_activity,
                up.activity_module,
                up.last_active_at,
                COALESCE(up.show_online_status, 1) AS show_online_status,
                COALESCE(up.show_current_activity, 1) AS show_current_activity,
                MAX(CASE WHEN us.is_active = 1 THEN us.last_seen_at ELSE NULL END) AS latest_session_seen,
                COUNT(DISTINCT CASE WHEN us.is_active = 1 THEN us.tab_id ELSE NULL END) AS active_tabs
            FROM students s
            LEFT JOIN user_presence up ON s.id = up.student_id
            LEFT JOIN user_sessions us ON s.id = us.student_id AND us.is_active = 1
            GROUP BY s.id, s.name, s.avatar_url, up.current_activity,
                     up.activity_module, up.last_active_at,
                     up.show_online_status, up.show_current_activity
            ORDER BY s.name ASC
            """
        ).fetchall()

        users = []
        online_count = 0
        away_count = 0
        active_today_count = 0
        recently_active_count = 0
        viewer_privacy = {"show_online_status": True, "show_current_activity": True}

        for row in rows:
            sid = int(row["student_id"])
            is_self = viewer_student_id is not None and sid == int(viewer_student_id)
            show_online = bool(row["show_online_status"])
            show_activity = bool(row["show_current_activity"])

            if is_self:
                viewer_privacy = {
                    "show_online_status": show_online,
                    "show_current_activity": show_activity,
                }

            # Privacy enforcement: hide invisible students from public / other viewers completely
            if not show_online and not is_self:
                continue

            session_seen_dt = self._parse_dt(row["latest_session_seen"])
            last_active_dt = self._parse_dt(row["last_active_at"]) or session_seen_dt

            if not show_online:
                status = "hidden"
            elif session_seen_dt and session_seen_dt >= online_cutoff:
                status = "online"
            elif session_seen_dt and session_seen_dt >= away_cutoff:
                status = "away"
            else:
                status = "offline"

            if status == "online":
                online_count += 1
            elif status == "away":
                away_count += 1

            is_recent = bool(last_active_dt and last_active_dt >= recent_cutoff and show_online)
            is_today = bool(
                last_active_dt and last_active_dt.date().isoformat() == today_utc and show_online
            )
            if is_recent:
                recently_active_count += 1
            if is_today:
                active_today_count += 1

            visible_activity = (
                row["current_activity"] or "Viewing Behaviour Hub"
                if (show_activity or is_self)
                else "Learning quietly"
            )

            users.append(
                {
                    "public_id": self._public_id(sid),
                    "display_name": row["display_name"],
                    "avatar_url": row["avatar_url"] or "",
                    "status": status,
                    "current_activity": visible_activity,
                    "activity_module": (
                        row["activity_module"] or "dashboard"
                        if (show_activity or is_self)
                        else "private"
                    ),
                    "last_active_at": (
                        last_active_dt.isoformat() if last_active_dt else None
                    ),
                    "is_recently_active": is_recent,
                    "is_active_today": is_today,
                    **(
                        {
                            "is_self": True,
                            "active_tabs": int(row["active_tabs"] or 0),
                        }
                        if is_self
                        else ({"is_self": False} if viewer_student_id is not None else {})
                    ),
                }
            )

        status_rank = {"online": 0, "away": 1, "hidden": 2, "offline": 3}

        def _sort_key(u: dict):
            dt = self._parse_dt(u.get("last_active_at"))
            return (
                status_rank.get(u["status"], 9),
                -(dt.timestamp() if dt else 0.0),
                u["display_name"].lower(),
            )

        users.sort(key=_sort_key)

        return {
            "success": True,
            "server_time": now.isoformat(),
            "timeouts": {
                "online_seconds": Config.PRESENCE_ONLINE_TIMEOUT_SEC,
                "away_seconds": Config.PRESENCE_AWAY_TIMEOUT_SEC,
            },
            "stats": {
                "total_online": online_count,
                "total_away": away_count,
                "active_today": active_today_count,
                "recently_active": recently_active_count,
                "visible_users": len(users),
            },
            **(
                {"self_privacy": viewer_privacy}
                if viewer_student_id is not None
                else {}
            ),
            "users": users,
        }

    def get_public_live_users(self) -> dict:
        """
        Read-only public Live Users count for the pre-login Login Page.
        Exposes only the aggregate count of currently connected online students.
        """
        snapshot = self.get_live_users_snapshot(viewer_student_id=None)
        total_online = snapshot["stats"]["total_online"]
        return {
            "success": True,
            "server_time": snapshot["server_time"],
            "total_online": total_online,
            "stats": {
                "total_online": total_online,
            },
        }
