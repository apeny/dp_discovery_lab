
import sqlite3
from pathlib import Path

DB_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "dp_lab.sqlite3"
)


def get_connection():

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def init_db():

    conn = get_connection()

    conn.executescript("""

    CREATE TABLE IF NOT EXISTS projects (

        project_id TEXT PRIMARY KEY,

        name TEXT NOT NULL,

        created_at TEXT NOT NULL,

        updated_at TEXT NOT NULL

    );


    CREATE TABLE IF NOT EXISTS messages (

        message_id TEXT PRIMARY KEY,

        project_id TEXT NOT NULL,

        role TEXT NOT NULL,

        content TEXT NOT NULL,

        created_at TEXT NOT NULL,

        FOREIGN KEY(project_id)
        REFERENCES projects(project_id)

    );


    CREATE TABLE IF NOT EXISTS model_versions (

        model_version_id TEXT PRIMARY KEY,

        project_id TEXT NOT NULL,

        model_id TEXT NOT NULL,

        revision INTEGER NOT NULL,

        model_json TEXT NOT NULL,

        change_summary TEXT,

        validation_status TEXT,

        created_at TEXT NOT NULL,

        UNIQUE(project_id, model_id, revision),

        FOREIGN KEY(project_id)
        REFERENCES projects(project_id)

    );


    CREATE INDEX IF NOT EXISTS idx_messages_project
    ON messages(project_id);


    CREATE INDEX IF NOT EXISTS idx_versions_project
    ON model_versions(project_id, model_id, revision);

    """)

    conn.commit()
    conn.close()
