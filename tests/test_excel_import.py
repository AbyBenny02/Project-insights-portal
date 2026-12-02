import io
import sys
import datetime
from pathlib import Path

import openpyxl
import pytest
from fastapi import HTTPException
from starlette.datastructures import UploadFile

# Ensure project root is importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database


def make_xlsx_bytes(headers, rows):
    """Build an in-memory .xlsx workbook and return raw bytes."""
    wb = openpyxl.Workbook()
    ws = wb.active
    if headers is not None:
        ws.append(headers)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    buf.seek(0)
    return buf.getvalue()


def make_upload_file(filename, content_bytes):
    """Create a FastAPI/Starlette UploadFile backed by an in-memory BytesIO stream."""
    return UploadFile(filename=filename, file=io.BytesIO(content_bytes))


@pytest.fixture(scope="session")
def app_module(tmp_path_factory):
    """Redirect DB_PATH before importing main so main.init_db() never touches data/portal.db."""
    boot_db = tmp_path_factory.mktemp("boot") / "boot_portal.db"
    database.DB_PATH = str(boot_db)
    import main
    return main


@pytest.fixture
def isolated_db(tmp_path, monkeypatch, app_module):
    """Provide a fresh, isolated SQLite database per test."""
    test_db = tmp_path / "test_portal.db"
    monkeypatch.setattr(database, "DB_PATH", str(test_db))
    database.init_db()
    return test_db


@pytest.fixture
def auth_user(isolated_db, app_module):
    """Authenticate against the isolated test database using the seeded demo admin."""
    res = app_module.login(app_module.LoginRequest(username="admin", password="password123"))
    return app_module.get_current_user(f"Bearer {res['token']}")


# ---------------------------------------------------------------------------
# 1. Valid Excel Imports
# ---------------------------------------------------------------------------

def test_valid_excel_import_preview_and_confirm(app_module, auth_user):
    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status", "Last Reviewed At", "Comments"],
        [
            ["EP-NEW-001", "800A PCC Panel", "Apex Motors", "PCC Panel", "In progress", "2026-11-10", "Main feeder panel"],
            ["EP-NEW-002", "250 kVAr APFC", "Grid Works", "APFC Panel", "Completed", datetime.date(2026, 11, 1), "Harmonic filter bank"],
        ],
    )

    body = app_module.import_preview(file=make_upload_file("valid_projects.xlsx", xlsx_bytes), user=auth_user)
    assert body["errors"] == []
    assert len(body["valid_rows"]) == 2
    assert body["valid_rows"][0]["project_id"] == "EP-NEW-001"
    assert body["valid_rows"][1]["last_reviewed_at"] == "2026-11-01"

    conf = app_module.import_confirm(
        payload=app_module.ImportConfirmRequest(valid_rows=body["valid_rows"]),
        user=auth_user,
    )
    assert "error" not in conf
    assert "2" in conf.get("message", "")

    with database.get_db() as db:
        p1 = db.execute("SELECT * FROM projects WHERE project_id = 'EP-NEW-001'").fetchone()
        p2 = db.execute("SELECT * FROM projects WHERE project_id = 'EP-NEW-002'").fetchone()
        assert p1 is not None
        assert p1["project_name"] == "800A PCC Panel"
        assert p1["status"] == "In progress"
        assert p1["comments"] == "Main feeder panel"
        assert p2 is not None
        assert p2["status"] == "Completed"
        assert p2["last_reviewed_at"] == "2026-11-01"


def test_valid_excel_import_blank_optional_fields(app_module, auth_user):
    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status", "Last Reviewed At", "Comments"],
        [
            ["EP-OPT-001", "Substation Board", "Metro Rail", "LT Panel", "Not started", None, None],
        ],
    )

    body = app_module.import_preview(file=make_upload_file("blank_optional.xlsx", xlsx_bytes), user=auth_user)
    assert body["errors"] == []
    assert len(body["valid_rows"]) == 1

    conf = app_module.import_confirm(
        payload=app_module.ImportConfirmRequest(valid_rows=body["valid_rows"]),
        user=auth_user,
    )
    assert "error" not in conf

    with database.get_db() as db:
        row = db.execute("SELECT * FROM projects WHERE project_id = 'EP-OPT-001'").fetchone()
        assert row is not None
        assert row["last_reviewed_at"] is None
        assert row["comments"] == ""


def test_valid_excel_legacy_and_variant_status_normalization(app_module, auth_user):
    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status"],
        [
            ["EP-LEG-01", "Panel A", "Client A", "MCC Panel", "Planning"],
            ["EP-LEG-02", "Panel B", "Client B", "MCC Panel", "Review"],
            ["EP-LEG-03", "Panel C", "Client C", "MCC Panel", "Pending approval"],
            ["EP-LEG-04", "Panel D", "Client D", "MCC Panel", "in-progress"],
            ["EP-LEG-05", "Panel E", "Client E", "MCC Panel", "ON HOLD"],
        ],
    )

    body = app_module.import_preview(file=make_upload_file("legacy_statuses.xlsx", xlsx_bytes), user=auth_user)
    assert body["errors"] == []
    statuses = {r["project_id"]: r["status"] for r in body["valid_rows"]}
    assert statuses == {
        "EP-LEG-01": "Not started",
        "EP-LEG-02": "In progress",
        "EP-LEG-03": "In progress",
        "EP-LEG-04": "In progress",
        "EP-LEG-05": "On hold",
    }


# ---------------------------------------------------------------------------
# 2. Missing Mandatory Fields (PRD 5.6: ID, Name, Client, Type, Status)
# ---------------------------------------------------------------------------

def test_missing_project_id_rejected_in_preview(app_module, auth_user):
    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status"],
        [
            [None, "No ID Panel", "Client X", "MCC Panel", "In progress"],
            ["   ", "Whitespace ID Panel", "Client Y", "LT Panel", "Not started"],
        ],
    )

    body = app_module.import_preview(file=make_upload_file("missing_id.xlsx", xlsx_bytes), user=auth_user)
    assert body["valid_rows"] == []
    assert len(body["errors"]) == 2


@pytest.mark.parametrize(
    "missing_field_row",
    [
        ["EP-MISS-NAME", None, "Client A", "MCC Panel", "In progress"],
        ["EP-MISS-CLIENT", "Panel A", None, "MCC Panel", "In progress"],
        ["EP-MISS-TYPE", "Panel A", "Client A", None, "In progress"],
        ["EP-MISS-STATUS", "Panel A", "Client A", "MCC Panel", None],
    ],
    ids=["missing_project_name", "missing_client_name", "missing_project_type", "missing_status"],
)
def test_missing_mandatory_fields_rejected_in_preview(app_module, auth_user, missing_field_row):
    """PRD 5.6 requires Project ID, Project Name, Client Name, Project Type, and Status."""
    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status"],
        [missing_field_row],
    )

    body = app_module.import_preview(file=make_upload_file("missing_mandatory.xlsx", xlsx_bytes), user=auth_user)
    assert body["valid_rows"] == [], f"Expected row to be rejected per PRD 5.6, but got valid_rows={body['valid_rows']}"
    assert len(body["errors"]) == 1


def test_confirm_revalidates_and_rejects_missing_mandatory_fields(app_module, auth_user):
    """PRD 5.6: Server must revalidate submitted rows at confirmation time and raise HTTP 400."""
    payload = app_module.ImportConfirmRequest(
        valid_rows=[
            {"project_id": "EP-BYPASS-01", "project_name": "", "client_name": "", "project_type": "", "status": ""}
        ]
    )
    with pytest.raises(HTTPException) as exc_info:
        app_module.import_confirm(payload=payload, user=auth_user)
    assert exc_info.value.status_code == 400

    with database.get_db() as db:
        row = db.execute("SELECT * FROM projects WHERE project_id = 'EP-BYPASS-01'").fetchone()
        assert row is None


# ---------------------------------------------------------------------------
# 3. Duplicate Project IDs
# ---------------------------------------------------------------------------

def test_intra_batch_duplicate_project_ids_rejected_in_preview(app_module, auth_user):
    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status"],
        [
            ["EP-DUP-01", "First Panel", "Client A", "MCC Panel", "In progress"],
            ["EP-DUP-01", "Duplicate Panel", "Client B", "LT Panel", "Not started"],
        ],
    )

    body = app_module.import_preview(file=make_upload_file("intra_dup.xlsx", xlsx_bytes), user=auth_user)
    assert len(body["valid_rows"]) == 1
    assert body["valid_rows"][0]["project_name"] == "First Panel"
    assert len(body["errors"]) == 1
    assert "EP-DUP-01" in body["errors"][0]


def test_intra_batch_duplicate_project_ids_rejected_on_confirm(app_module, auth_user):
    """Direct confirm with intra-batch duplicate IDs must raise HTTP 400 rather than silent partial success."""
    payload = app_module.ImportConfirmRequest(
        valid_rows=[
            {"project_id": "EP-DUP-02", "project_name": "Panel 1", "client_name": "Client A", "project_type": "MCC Panel", "status": "In progress"},
            {"project_id": "EP-DUP-02", "project_name": "Panel 2", "client_name": "Client B", "project_type": "LT Panel", "status": "Not started"},
        ]
    )
    with pytest.raises(HTTPException) as exc_info:
        app_module.import_confirm(payload=payload, user=auth_user)
    assert exc_info.value.status_code == 400


# ---------------------------------------------------------------------------
# 4. Invalid Statuses
# ---------------------------------------------------------------------------

def test_invalid_status_rejected_in_preview(app_module, auth_user):
    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status"],
        [
            ["EP-BADST-01", "Panel X", "Client X", "MCC Panel", "Cancelled"],
            ["EP-BADST-02", "Panel Y", "Client Y", "LT Panel", "Archived"],
        ],
    )

    body = app_module.import_preview(file=make_upload_file("bad_status.xlsx", xlsx_bytes), user=auth_user)
    assert body["valid_rows"] == []
    assert len(body["errors"]) == 2
    assert "Unsupported project status" in body["errors"][0]


def test_invalid_status_rejected_with_http_400_on_confirm(app_module, auth_user):
    """PRD 5.6: Confirm must revalidate statuses and raise HTTPException(400) on invalid status."""
    payload = app_module.ImportConfirmRequest(
        valid_rows=[
            {"project_id": "EP-BADST-03", "project_name": "Panel Z", "client_name": "Client Z", "project_type": "MCC Panel", "status": "Cancelled"}
        ]
    )
    with pytest.raises(HTTPException) as exc_info:
        app_module.import_confirm(payload=payload, user=auth_user)
    assert exc_info.value.status_code == 400

    with database.get_db() as db:
        row = db.execute("SELECT * FROM projects WHERE project_id = 'EP-BADST-03'").fetchone()
        assert row is None


# ---------------------------------------------------------------------------
# 5. Existing Record Protection
# ---------------------------------------------------------------------------

def test_existing_project_id_rejected_in_preview_and_protected(app_module, auth_user):
    """Existing project EP-2026-001 must be rejected in preview and remain unaltered in DB."""
    with database.get_db() as db:
        before = dict(db.execute("SELECT * FROM projects WHERE project_id = 'EP-2026-001'").fetchone())

    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status"],
        [
            ["EP-2026-001", "ATTEMPTED OVERWRITE", "Evil Client", "PCC Panel", "Completed"],
        ],
    )

    body = app_module.import_preview(file=make_upload_file("existing_id.xlsx", xlsx_bytes), user=auth_user)
    assert body["valid_rows"] == []
    assert len(body["errors"]) == 1
    assert "EP-2026-001" in body["errors"][0]

    with database.get_db() as db:
        after = dict(db.execute("SELECT * FROM projects WHERE project_id = 'EP-2026-001'").fetchone())
        assert after == before


def test_existing_project_id_not_overwritten_and_reports_conflict_on_confirm(app_module, auth_user):
    """Bypassing preview to confirm an existing ID must never overwrite it and must raise HTTP 400/409."""
    with database.get_db() as db:
        before = dict(db.execute("SELECT * FROM projects WHERE project_id = 'EP-2026-001'").fetchone())

    payload = app_module.ImportConfirmRequest(
        valid_rows=[
            {"project_id": "EP-2026-001", "project_name": "OVERWRITTEN", "client_name": "New Client", "project_type": "PCC Panel", "status": "Completed"}
        ]
    )
    with pytest.raises(HTTPException) as exc_info:
        app_module.import_confirm(payload=payload, user=auth_user)
    assert exc_info.value.status_code in (400, 409)

    with database.get_db() as db:
        after = dict(db.execute("SELECT * FROM projects WHERE project_id = 'EP-2026-001'").fetchone())
        assert after == before, "Existing project record was overwritten!"


# ---------------------------------------------------------------------------
# 6. Additional Edge Cases & Access Control
# ---------------------------------------------------------------------------

def test_import_requires_authentication(isolated_db, app_module):
    with pytest.raises(HTTPException) as exc_missing:
        app_module.get_current_user(authorization=None)
    assert exc_missing.value.status_code == 401

    with pytest.raises(HTTPException) as exc_bad:
        app_module.get_current_user(authorization="Bearer invalid-token")
    assert exc_bad.value.status_code == 401


def test_unsupported_file_extension_rejected(app_module, auth_user):
    with pytest.raises(HTTPException) as exc_info:
        app_module.import_preview(
            file=make_upload_file("projects.json", b'[{"project_id": "EP-1"}]'),
            user=auth_user,
        )
    assert exc_info.value.status_code == 400
    assert "Unsupported file type" in exc_info.value.detail


def test_invalid_review_date_string_rejected_in_preview(app_module, auth_user):
    """Unparseable review dates must fail validation instead of saving garbage strings into SQLite."""
    xlsx_bytes = make_xlsx_bytes(
        ["Project ID", "Project Name", "Client Name", "Project Type", "Status", "Last Reviewed At"],
        [["EP-BADDT-01", "Panel Date", "Client D", "LT Panel", "In progress", "not-a-valid-date"]],
    )
    body = app_module.import_preview(file=make_upload_file("bad_date.xlsx", xlsx_bytes), user=auth_user)
    assert body["valid_rows"] == [], f"Invalid date was accepted into valid_rows: {body['valid_rows']}"
    assert len(body["errors"]) == 1


def test_empty_xlsx_workbook_returns_error(app_module, auth_user):
    """An empty workbook with no headers should report a clear validation error or raise HTTP 400."""
    xlsx_bytes = make_xlsx_bytes(None, [])
    try:
        body = app_module.import_preview(file=make_upload_file("empty.xlsx", xlsx_bytes), user=auth_user)
        assert len(body.get("errors", [])) > 0, f"Empty workbook produced no errors: {body}"
    except HTTPException as exc:
        assert exc.status_code == 400
