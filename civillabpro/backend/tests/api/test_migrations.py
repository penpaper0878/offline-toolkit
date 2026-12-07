"""The Alembic history must build exactly the schema the models describe."""

import os
import pathlib

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext

from alembic import command
from app.core.database import Base, make_engine
from app.core.migrations import include_name_filter
from app.modules import models_registry  # noqa: F401

BACKEND = pathlib.Path(__file__).resolve().parents[2]


def test_migrations_match_the_models(tmp_path):
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
    assert diff == []
    command.downgrade(cfg, "base")
    with engine.connect() as conn:
        tables = {r[0] for r in conn.exec_driver_sql("select name from sqlite_master where type='table'")}
    engine.dispose()
    assert tables <= {"alembic_version"}


def _project_at(conn, org_id, code, name):
    """A project as its table was before 0009 (no restricted column)."""
    import uuid

    from sqlalchemy import text

    pid = uuid.uuid4()
    conn.execute(text("INSERT INTO projects (id, org_id, code, name, client, location, state, project_type, status, description, created_at, updated_at) "
                      "VALUES (:id, :org, :code, :name, '', '', '', 'building', 'active', '', :t, :t)"),
                 {"id": pid.hex, "org": org_id.hex, "code": code, "name": name, "t": "2026-11-01 10:00:00.000000"})
    return pid


def _audit_at(conn, org_id, who, action, entity_type, entity_id, summary, when):
    """An audit entry as its table was before 0009 (no project column)."""
    import uuid

    from sqlalchemy import text

    conn.execute(text("INSERT INTO audit_log (id, org_id, user_name, action, entity_type, entity_id, summary, detail, created_at) "
                      "VALUES (:id, :org, :who, :action, :type, :eid, :summary, '{}', :t)"),
                 {"id": uuid.uuid4().hex, "org": org_id.hex, "who": who, "action": action, "type": entity_type, "eid": entity_id, "summary": summary,
                  "t": when.strftime("%Y-%m-%d %H:%M:%S.%f")})


def test_0007_takes_the_checker_of_a_superseded_revision_from_the_audit_log(tmp_path):
    """Revisions superseded before 0.9.0 recorded only that they were approved; the audit log names who approved each."""
    import uuid
    from datetime import UTC, datetime

    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.modules.structural.models import StructuralDesign

    url = f"sqlite:///{tmp_path / 'backfill.db'}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "0006")
    engine = make_engine(url)
    org_id = uuid.uuid4()
    with engine.begin() as conn:  # the organisation as its table was at 0006: 0008 added the letterhead's columns
        conn.execute(text("INSERT INTO organizations (id, name, kind, created_at, updated_at) VALUES (:id, 'Sahyadri Consultants', 'consultant', :t, :t)"),
                     {"id": org_id.hex, "t": "2026-11-01 10:00:00.000000"})
        project_id = _project_at(conn, org_id, "J-1", "Hall")
    with Session(engine) as db:  # this table is the same at 0006 and at head
        design = StructuralDesign(org_id=org_id, project_id=project_id, element_type="beam", name="B1", status="ok", revision=3,
                                  engine_version="1.4.0", inputs={}, result={})
        db.add(design)
        db.commit()
        design_id = design.id.hex
    at = [datetime(2026, 11, d, 10, 0, tzinfo=UTC) for d in (1, 2, 3, 4)]
    with engine.begin() as conn:
        for who, rev, when in (("Asha", 1, at[0]), ("Ravi", 1, at[1]), ("Meera", 2, at[2])):  # R1 approved twice: the later counts
            _audit_at(conn, org_id, who, "design.approved", "structural_design", design_id, f"RCC beam B1 R{rev} approved", when)
        _audit_at(conn, org_id, "Nobody", "design.updated", "structural_design", design_id, "RCC beam B1 R0 approved", at[3])  # not an approval
    with engine.begin() as conn:
        for rev, review in ((0, "approved"), (1, "approved"), (2, "draft")):
            conn.execute(text("INSERT INTO structural_design_revisions (id, design_id, revision, status, review_status, engine_version, inputs, result, "
                              "saved_by_name, created_at) VALUES (:id, :d, :r, 'ok', :rs, '1.4.0', '{}', '{}', 'Asha', '2026-11-05 10:00:00.000000')"),
                         {"id": f"{rev:032x}", "d": design_id, "r": rev, "rs": review})
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT revision, approved_by_name, approved_at FROM structural_design_revisions ORDER BY revision")).fetchall()
    engine.dispose()
    # R0: approved, no entry for it (not recorded); R1: the later approval; R2: a draft, whatever the log says
    assert [(r[0], r[1], r[2] is not None) for r in rows] == [(0, "", False), (1, "Ravi", True), (2, "", False)]
    assert rows[1][2].startswith("2026-11-02 10:00:00")


def test_0009_names_the_project_of_each_earlier_audit_entry(tmp_path):
    """Entries written before 0.9.0 name no project; 0009 takes it from what each records, so that a project restricted later
    hides its history too."""
    import uuid
    from datetime import UTC, datetime

    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.modules.estimation.models import Estimate
    from app.modules.structural.models import StructuralDesign

    url = f"sqlite:///{tmp_path / 'members.db'}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "0008")
    engine = make_engine(url)
    org_id = uuid.uuid4()
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO organizations (id, name, kind, address, contact, created_at, updated_at) "
                          "VALUES (:id, 'Sahyadri Consultants', 'consultant', '', '', :t, :t)"), {"id": org_id.hex, "t": "2026-11-01 10:00:00.000000"})
        project_id = _project_at(conn, org_id, "J-1", "Hall")
    with Session(engine) as db:  # these tables are the same at 0008 and at head
        design = StructuralDesign(org_id=org_id, project_id=project_id, element_type="beam", name="B1", status="ok", engine_version="1.4.0",
                                  inputs={}, result={})
        estimate = Estimate(org_id=org_id, project_id=project_id, title="Hall", doc={})
        db.add_all([design, estimate])
        db.commit()
        design_id, estimate_id = design.id.hex, estimate.id.hex
    when = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    with engine.begin() as conn:
        for action, kind, eid in (("project.created", "project", project_id.hex), ("design.created", "structural_design", design_id),
                                  ("estimate.issued", "estimate", estimate_id), ("mb.recorded", "estimate", estimate_id),
                                  ("design.deleted", "structural_design", uuid.uuid4().hex), ("organization.updated", "organization", org_id.hex)):
            _audit_at(conn, org_id, "Asha", action, kind, eid, action, when)
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = dict(conn.execute(text("SELECT action, project_id FROM audit_log")).fetchall())
        restricted = conn.execute(text("SELECT restricted FROM projects")).scalar_one()
    engine.dispose()
    assert {a: p for a, p in rows.items() if p is not None} == {a: project_id.hex for a in ("project.created", "design.created", "estimate.issued", "mb.recorded")}
    assert rows["design.deleted"] is None and rows["organization.updated"] is None  # a deleted design's project is unknown
    assert restricted in (0, False)  # every existing project stays open to its organisation


def test_a_table_rebuilt_on_sqlite_keeps_the_rows_that_refer_to_it(tmp_path):
    """A batch operation rebuilds a SQLite table (copy, drop, rename). Dropping projects with foreign keys enforced would delete every
    design through ON DELETE CASCADE; env.py migrates with them off and checks the references before committing."""
    import shutil

    from alembic.script import ScriptDirectory
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.modules.identity.models import Organization
    from app.modules.projects.models import Project
    from app.modules.structural.models import StructuralDesign

    scripts = tmp_path / "alembic"
    shutil.copytree(BACKEND / "alembic", scripts, ignore=shutil.ignore_patterns("__pycache__"))
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(scripts))
    head = ScriptDirectory.from_config(cfg).get_current_head()
    (scripts / "versions" / "9999_rebuild_projects.py").write_text(
        "import sqlalchemy as sa\nfrom alembic import op\n"
        f"revision = '9999'\ndown_revision = '{head}'\nbranch_labels = None\ndepends_on = None\n"
        "def upgrade():\n"
        "    with op.batch_alter_table('projects', recreate='always') as b:\n"
        "        b.alter_column('name', existing_type=sa.String(200), nullable=False)\n"
        "def downgrade():\n    pass\n")
    url = f"sqlite:///{tmp_path / 'rebuild.db'}"
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, head)
    engine = make_engine(url)
    with Session(engine) as db:
        org = Organization(name="Sahyadri Consultants", kind="consultant")
        db.add(org)
        db.flush()
        project = Project(org_id=org.id, code="J-1", name="Hall")
        db.add(project)
        db.flush()
        db.add(StructuralDesign(org_id=org.id, project_id=project.id, element_type="beam", name="B1", status="ok", engine_version="1.4.0",
                                inputs={}, result={}))
        db.commit()
    command.upgrade(cfg, "9999")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM structural_designs")).scalar_one() == 1
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "9999"
    engine.dispose()


PG_URL = os.environ.get("CLP_TEST_DATABASE_URL", "")


@pytest.mark.skipif(not PG_URL.startswith("postgresql"), reason="needs CLP_TEST_DATABASE_URL pointing at PostgreSQL")
def test_extension_tables_are_ignored_but_real_drift_is_not():
    """PostGIS and its geocoder install tables of their own; they are not drift, a stray table of ours is."""
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", PG_URL)
    engine = make_engine(PG_URL)
    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
    command.upgrade(cfg, "head")
    try:
        with engine.begin() as conn:
            # A table that belongs to an extension (plpgsql is always installed), as PostGIS tables do...
            conn.exec_driver_sql("CREATE TABLE clp_probe_extension_owned (id int)")
            conn.exec_driver_sql("ALTER EXTENSION plpgsql ADD TABLE clp_probe_extension_owned")
            # ...and one that belongs to nothing: a table left behind by a removed model.
            conn.exec_driver_sql("CREATE TABLE clp_probe_stray (id int)")
        with engine.connect() as conn:
            opts = {"compare_type": True, "include_name": include_name_filter(conn, Base.metadata)}
            diff = compare_metadata(MigrationContext.configure(conn, opts=opts), Base.metadata)
        removed = {d[1].name for d in diff if d[0] == "remove_table"}
        # Only the stray table is reported: not the probe, and on a PostGIS database not
        # spatial_ref_sys, the topology tables or the geocoder tables either.
        assert removed == {"clp_probe_stray"}
        assert [d for d in diff if d[0] != "remove_table"] == []
    finally:
        with engine.begin() as conn:
            conn.exec_driver_sql("ALTER EXTENSION plpgsql DROP TABLE clp_probe_extension_owned")
            conn.exec_driver_sql("DROP TABLE clp_probe_extension_owned")
            conn.exec_driver_sql("DROP TABLE clp_probe_stray")
        command.downgrade(cfg, "base")
        with engine.begin() as conn:
            conn.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
        engine.dispose()
