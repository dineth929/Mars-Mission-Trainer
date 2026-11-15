import sys
from contextlib import contextmanager
try:
    import sqlite3          # desktop only; the browser build uses localStorage
except ImportError:
    sqlite3 = None
from pathlib import Path
import json

_root = Path(__file__).resolve().parent.parent
_db_path = _root / "database" / "game.db"
_data_dir = _root / "data"

# In the browser (pygbag) there is no real disk, so the player's name, age and
# history are kept as JSON in the browser's localStorage instead of game.db.
IS_WEB = sys.platform == "emscripten"
_STORE_KEY = "junior_astronaut_save_v1"
_state = None


def _web_state():
    global _state
    if _state is None:
        _state = {"user": None, "history": []}
        try:
            from platform import window            # only exists under pygbag
            raw = window.localStorage.getItem(_STORE_KEY)
            if raw:
                _state = json.loads(str(raw))
        except Exception:
            pass                                   # fall back to memory only
    return _state


def _web_save():
    try:
        from platform import window
        window.localStorage.setItem(_STORE_KEY, json.dumps(_state))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Curated NASA data (read-only JSON files in /data)
# ---------------------------------------------------------------------------
def _load_json(filename, default):
    try:
        return json.loads((_data_dir / filename).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def load_flares():
    """Archived real solar flares (NASA DONKI). Returns [] if the file is missing."""
    return _load_json("donki_flares.json", [])


def load_facts():
    """Dict of fact_id -> {"text", "source"} used in the 'Did you know?' screen."""
    return _load_json("nasa_facts.json", {})


def load_health_facts():
    """List of astronaut health/research facts (NASA OSDR / Human Research Program)."""
    return _load_json("osdr_health_facts.json", [])


# ---------------------------------------------------------------------------
# Player database
# ---------------------------------------------------------------------------
@contextmanager
def get_connection():
    """Yield a connection that commits on success, rolls back on error,
    and is always closed afterwards."""
    connection = sqlite3.connect(_db_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def reset_data():
    """Forget the player (name, age) and the whole history."""
    global _state
    if IS_WEB:
        _state = {"user": None, "history": []}
        _web_save()
    elif _db_path.exists():
        _db_path.unlink()


def initialize_user():
    if IS_WEB:
        _web_state()
        return
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS user (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                name TEXT NOT NULL,
                age TEXT NOT NULL
            )
        """)

def personal_infor_read():
    if IS_WEB:
        user = _web_state()["user"]
        return tuple(user) if user else None
    with get_connection() as connection:
        row = connection.execute(
            "SELECT name, age FROM user"
        ).fetchone()
    return row

def personal_infor_write(name, age):
    if IS_WEB:
        _web_state()["user"] = [name, age]
        _web_save()
        return
    with get_connection() as connection:
        connection.execute("""
            INSERT INTO user (id, name, age) VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE
                SET name = excluded.name, age = excluded.age
        """, (name, age))

def initialize_history():
    if IS_WEB:
        _web_state()
        return
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                status TEXT NOT NULL,
                resources TEXT NOT NULL DEFAULT '{}',
                experiments INTEGER NOT NULL,
                sol INTEGER NOT NULL
            )
        """)

def history_read():
    if IS_WEB:
        return [(status, resources, experiments, sol)
                for status, resources, experiments, sol in _web_state()["history"]]
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT status, resources, experiments, sol FROM history ORDER BY id"
        ).fetchall()
    return [(status, json.loads(resources), experiments, sol)
            for status, resources, experiments, sol in rows]

def history_write(status, resources, experiments, sol):
    if IS_WEB:
        _web_state()["history"].append([status, resources, experiments, sol])
        _web_save()
        return
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO history (status, resources, experiments, sol) VALUES (?, ?, ?, ?)",
            (status, json.dumps(resources), experiments, sol),
        )
