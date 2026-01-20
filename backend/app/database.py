"""SQLite database helpers.

This module encapsulates low‑level database operations for the
application.  SQLite is used for simplicity; in a real application
you would probably swap this out for PostgreSQL or another more
robust database.  All functions return plain Python values rather
than ORM objects to keep dependencies minimal.
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

from .config import settings
from .logger import logger, log_error

def _ensure_tables(conn: sqlite3.Connection) -> None:
    """Create the users and tracks tables if they don't already exist."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            email_verified BOOLEAN DEFAULT 0,
            verification_code TEXT,
            verification_expires DATETIME,
            last_generation DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_login DATETIME,
            is_active BOOLEAN DEFAULT 1
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tracks (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            file_path TEXT NOT NULL,
            prompt TEXT,
            duration REAL,
            bpm INTEGER,
            style TEXT,
            language TEXT,
            provider TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
        """
    )
    
    # Add new columns if they don't exist (for backward compatibility)
    try:
        conn.execute("ALTER TABLE users ADD COLUMN email TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE users ADD COLUMN email_verified BOOLEAN DEFAULT 0")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE users ADD COLUMN verification_code TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE users ADD COLUMN verification_expires DATETIME")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE users ADD COLUMN last_generation DATETIME")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE users ADD COLUMN last_login DATETIME")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT 1")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE tracks ADD COLUMN prompt TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE tracks ADD COLUMN duration REAL")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE tracks ADD COLUMN bpm INTEGER")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE tracks ADD COLUMN style TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE tracks ADD COLUMN language TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        conn.execute("ALTER TABLE tracks ADD COLUMN provider TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    conn.commit()


@contextmanager
def get_connection():
    """Context manager that yields a SQLite connection.

    Ensures that the required tables exist when the database is first opened.
    The caller is responsible for closing the connection.
    """
    db_path: Path = settings.DB_PATH
    # Create parent directory if necessary
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        _ensure_tables(conn)
        yield conn
    except Exception as e:
        log_error(e, {"context": "database_connection"})
        raise
    finally:
        conn.close()


def get_user_track_count(user_id: str) -> int:
    """Return the number of tracks the given user has generated."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT COUNT(*) AS count FROM tracks WHERE user_id = ?",
                (user_id,),
            )
            row = cur.fetchone()
            return row["count"] if row else 0
    except Exception as e:
        log_error(e, {"context": "get_user_track_count", "user_id": user_id})
        return 0


def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    """Get user information by user ID."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT * FROM users WHERE id = ? AND is_active = 1",
                (user_id,),
            )
            row = cur.fetchone()
            if row:
                return dict(row)
            return None
    except Exception as e:
        log_error(e, {"context": "get_user_by_id", "user_id": user_id})
        return None


def create_user_if_not_exists(user_id: str, password_hash: Optional[str] = None) -> None:
    """Insert a user into the database if they do not already exist."""
    try:
        with get_connection() as conn:
            if password_hash:
                conn.execute(
                    "INSERT OR REPLACE INTO users (id, password_hash, created_at, is_active) VALUES (?, ?, ?, ?)",
                    (user_id, password_hash, datetime.now(), True),
                )
            else:
                conn.execute(
                    "INSERT OR IGNORE INTO users (id, created_at, is_active) VALUES (?, ?, ?)",
                    (user_id, datetime.now(), True),
                )
            conn.commit()
    except Exception as e:
        log_error(e, {"context": "create_user_if_not_exists", "user_id": user_id})
        raise


def create_user_by_email(email: str) -> str:
    """Create a new user with email and return user ID."""
    try:
        user_id = f"user_{email.replace('@', '_').replace('.', '_')}_{int(datetime.now().timestamp())}"
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users (id, email, created_at, is_active) VALUES (?, ?, ?, ?)",
                (user_id, email, datetime.now(), True),
            )
            conn.commit()
        return user_id
    except Exception as e:
        log_error(e, {"context": "create_user_by_email", "email": email})
        raise


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Get user information by email."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT * FROM users WHERE email = ? AND is_active = 1",
                (email,),
            )
            row = cur.fetchone()
            if row:
                return dict(row)
            return None
    except Exception as e:
        log_error(e, {"context": "get_user_by_email", "email": email})
        return None


def set_verification_code(email: str, verification_code: str, expires_in_hours: int = 24) -> bool:
    """Set verification code for email verification."""
    try:
        expires_at = datetime.now().replace(microsecond=0) + timedelta(hours=expires_in_hours)
        with get_connection() as conn:
            conn.execute(
                "UPDATE users SET verification_code = ?, verification_expires = ? WHERE email = ?",
                (verification_code, expires_at, email),
            )
            conn.commit()
        return True
    except Exception as e:
        log_error(e, {"context": "set_verification_code", "email": email})
        return False


def verify_email_code(email: str, verification_code: str) -> bool:
    """Verify email with verification code."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT verification_code, verification_expires FROM users WHERE email = ?",
                (email,),
            )
            row = cur.fetchone()
            if not row:
                return False
            
            stored_code = row["verification_code"]
            expires_at = datetime.fromisoformat(row["verification_expires"])
            
            if not stored_code or stored_code != verification_code:
                return False
            
            if datetime.now() > expires_at:
                return False
            
            # Mark email as verified and clear verification code
            conn.execute(
                "UPDATE users SET email_verified = 1, verification_code = NULL, verification_expires = NULL WHERE email = ?",
                (email,),
            )
            conn.commit()
            return True
            
    except Exception as e:
        log_error(e, {"context": "verify_email_code", "email": email})
        return False


def can_generate_music(email: str) -> bool:
    """Check if user can generate music (24-hour cooldown)."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT last_generation, email_verified FROM users WHERE email = ?",
                (email,),
            )
            row = cur.fetchone()
            if not row:
                return False
            
            if not row["email_verified"]:
                return False
            
            last_generation = row["last_generation"]
            if not last_generation:
                return True
            
            # Check if 24 hours have passed since last generation
            last_gen_time = datetime.fromisoformat(last_generation)
            time_diff = datetime.now() - last_gen_time
            return time_diff.total_seconds() >= 24 * 3600  # 24 hours in seconds
            
    except Exception as e:
        log_error(e, {"context": "can_generate_music", "email": email})
        return False


def update_last_generation(email: str) -> bool:
    """Update last generation timestamp for user."""
    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE users SET last_generation = ? WHERE email = ?",
                (datetime.now(), email),
            )
            conn.commit()
        return True
    except Exception as e:
        log_error(e, {"context": "update_last_generation", "email": email})
        return False


def update_user_last_login(user_id: str) -> None:
    """Update the last login timestamp for a user."""
    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE users SET last_login = ? WHERE id = ?",
                (datetime.now(), user_id),
            )
            conn.commit()
    except Exception as e:
        log_error(e, {"context": "update_user_last_login", "user_id": user_id})


def deactivate_user(user_id: str) -> bool:
    """Deactivate a user account."""
    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE users SET is_active = 0 WHERE id = ?",
                (user_id,),
            )
            conn.commit()
            return True
    except Exception as e:
        log_error(e, {"context": "deactivate_user", "user_id": user_id})
        return False


def add_track(user_id: str, track_id: str, file_path: str, prompt: str = None, 
              duration: float = None, bpm: int = None, style: str = None, 
              language: str = None, provider: str = None) -> None:
    """Insert a record for a generated track."""
    try:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO tracks 
                   (id, user_id, file_path, prompt, duration, bpm, style, language, provider) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (track_id, user_id, str(file_path), prompt, duration, bpm, style, language, provider),
            )
            conn.commit()
    except Exception as e:
        log_error(e, {"context": "add_track", "user_id": user_id, "track_id": track_id})
        raise


def get_track_by_id(track_id: str) -> Optional[Dict[str, Any]]:
    """Get track information by track ID."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT * FROM tracks WHERE id = ?",
                (track_id,),
            )
            row = cur.fetchone()
            if row:
                return dict(row)
            return None
    except Exception as e:
        log_error(e, {"context": "get_track_by_id", "track_id": track_id})
        return None


def get_user_tracks(user_id: str) -> list:
    """Get all tracks for a specific user."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT * FROM tracks WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            )
            rows = cur.fetchall()
            return [dict(row) for row in rows]
    except Exception as e:
        log_error(e, {"context": "get_user_tracks", "user_id": user_id})
        return []


def delete_track(track_id: str) -> bool:
    """Delete a track record from the database."""
    try:
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM tracks WHERE id = ?",
                (track_id,),
            )
            conn.commit()
            return True
    except Exception as e:
        log_error(e, {"context": "delete_track", "track_id": track_id})
        return False


def get_database_stats() -> Dict[str, Any]:
    """Get database statistics for monitoring."""
    try:
        with get_connection() as conn:
            # User stats
            cur = conn.execute("SELECT COUNT(*) as total_users FROM users WHERE is_active = 1")
            total_users = cur.fetchone()["total_users"]
            
            # Track stats
            cur = conn.execute("SELECT COUNT(*) as total_tracks FROM tracks")
            total_tracks = cur.fetchone()["total_tracks"]
            
            # Recent activity
            cur = conn.execute(
                "SELECT COUNT(*) as recent_tracks FROM tracks WHERE created_at > datetime('now', '-24 hours')"
            )
            recent_tracks = cur.fetchone()["recent_tracks"]
            
            return {
                "total_users": total_users,
                "total_tracks": total_tracks,
                "recent_tracks_24h": recent_tracks,
                "database_path": str(settings.DB_PATH),
                "last_updated": datetime.now().isoformat()
            }
    except Exception as e:
        log_error(e, {"context": "get_database_stats"})
        return {}


def validate_user_id(user_id: str) -> bool:
    """Validate user ID format and content."""
    if not user_id or not isinstance(user_id, str):
        return False
    
    # Check length
    if len(user_id) < 3 or len(user_id) > 50:
        return False
    
    # Check for invalid characters (basic validation)
    invalid_chars = ['<', '>', '"', "'", '&', ';', '(', ')', '{', '}', '[', ']']
    if any(char in user_id for char in invalid_chars):
        return False
    
    return True