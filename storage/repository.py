
import json
import uuid

from datetime import datetime, timezone

from .database import get_connection


def now():
    return datetime.now(timezone.utc).isoformat()


def create_project(name):

    project_id = str(uuid.uuid4())
    t = now()

    conn = get_connection()

    conn.execute(
        """
        INSERT INTO projects
        VALUES (?, ?, ?, ?)
        """,
        (project_id, name, t, t)
    )

    conn.commit()
    conn.close()

    return project_id


def list_projects():

    conn = get_connection()

    rows = conn.execute(
        "SELECT * FROM projects ORDER BY updated_at DESC"
    ).fetchall()

    conn.close()

    return [dict(r) for r in rows]


def get_project(project_id):

    conn = get_connection()

    row = conn.execute(
        "SELECT * FROM projects WHERE project_id=?",
        (project_id,)
    ).fetchone()

    conn.close()

    return dict(row) if row else None


def add_message(project_id, role, content):

    message_id = str(uuid.uuid4())

    conn = get_connection()

    conn.execute(
        """
        INSERT INTO messages
        VALUES (?, ?, ?, ?, ?)
        """,
        (message_id, project_id, role, content, now())
    )

    conn.execute(
        "UPDATE projects SET updated_at=? WHERE project_id=?",
        (now(), project_id)
    )

    conn.commit()
    conn.close()


def get_messages(project_id):

    conn = get_connection()

    rows = conn.execute(
        """
        SELECT role, content, created_at
        FROM messages
        WHERE project_id=?
        ORDER BY created_at ASC
        """,
        (project_id,)
    ).fetchall()

    conn.close()

    return [dict(r) for r in rows]


def save_model_version(
    project_id,
    model,
    change_summary="模型更新",
    validation_status="not_checked"
):

    model_json = json.dumps(
        model.model_dump(mode="json"),
        ensure_ascii=False,
        indent=2
    )

    conn = get_connection()

    latest = conn.execute(
        """
        SELECT *
        FROM model_versions
        WHERE project_id=? AND model_id=?
        ORDER BY revision DESC
        LIMIT 1
        """,
        (project_id, model.model_id)
    ).fetchone()

    # 内容没有改变，不重复保存
    if latest and latest["model_json"] == model_json:

        version_id = latest["model_version_id"]

        conn.close()

        return version_id, False

    revision = (
        latest["revision"] + 1
        if latest else 1
    )

    version_id = str(uuid.uuid4())

    conn.execute(
        """
        INSERT INTO model_versions
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            version_id,
            project_id,
            model.model_id,
            revision,
            model_json,
            change_summary,
            validation_status,
            now()
        )
    )

    conn.execute(
        "UPDATE projects SET updated_at=? WHERE project_id=?",
        (now(), project_id)
    )

    conn.commit()
    conn.close()

    return version_id, True


def load_latest_model(project_id):

    conn = get_connection()

    row = conn.execute(
        """
        SELECT model_json
        FROM model_versions
        WHERE project_id=?
        ORDER BY revision DESC
        LIMIT 1
        """,
        (project_id,)
    ).fetchone()

    conn.close()

    return json.loads(row["model_json"]) if row else None


def list_model_versions(project_id):

    conn = get_connection()

    rows = conn.execute(
        """
        SELECT
            model_version_id,
            model_id,
            revision,
            change_summary,
            validation_status,
            created_at
        FROM model_versions
        WHERE project_id=?
        ORDER BY created_at DESC
        """,
        (project_id,)
    ).fetchall()

    conn.close()

    return [dict(r) for r in rows]


def load_model_version(model_version_id):

    conn = get_connection()

    row = conn.execute(
        """
        SELECT model_json
        FROM model_versions
        WHERE model_version_id=?
        """,
        (model_version_id,)
    ).fetchone()

    conn.close()

    return json.loads(row["model_json"]) if row else None


def export_project_bundle(project_id):

    project = get_project(project_id)

    messages = get_messages(project_id)

    conn = get_connection()

    versions = conn.execute(
        """
        SELECT *
        FROM model_versions
        WHERE project_id=?
        ORDER BY revision ASC
        """,
        (project_id,)
    ).fetchall()

    conn.close()

    return {
        "project": project,
        "messages": messages,
        "model_versions": [
            {
                **dict(v),
                "model": json.loads(v["model_json"])
            }
            for v in versions
        ]
    }
