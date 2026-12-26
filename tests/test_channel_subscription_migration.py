from pathlib import Path
from runpy import run_path

import pytest
import sqlalchemy as sa
from alembic.operations import Operations
from alembic.migration import MigrationContext


def test_channel_migration_detaches_deleted_role_without_losing_subscribers():
    migration = run_path(str(Path("nonebot_plugin_skland/migrations/8f35cd914ae2_channel_subscription.py")))
    engine = sa.create_engine("sqlite://")
    with engine.begin() as db:
        db.exec_driver_sql("PRAGMA foreign_keys=ON")
        db.exec_driver_sql("CREATE TABLE skland_characters (id INTEGER PRIMARY KEY)")
        db.exec_driver_sql("INSERT INTO skland_characters VALUES (1), (2)")
        with Operations.context(MigrationContext.configure(db)):
            migration["upgrade"]()

        metadata = sa.MetaData()
        metadata.reflect(db)
        grants = metadata.tables["skland_channel_authorization"]
        groups = metadata.tables["skland_channel_subscription"]
        grant = {"character_id": 1, "generation": 1, "seen_ids": ["old"], "last_checked_at": 123}
        db.execute(grants.insert(), dict(grant, id=1))
        with pytest.raises(sa.exc.IntegrityError):
            db.execute(grants.insert(), dict(grant, id=2))
        db.execute(groups.insert(), {"target": "group", "pending_ids": ["new"]})
        with pytest.raises(sa.exc.IntegrityError):
            db.execute(groups.insert(), {"target": "group", "pending_ids": []})
        db.exec_driver_sql("DELETE FROM skland_characters WHERE id=1")
        assert db.execute(sa.select(grants.c.character_id, grants.c.seen_ids)).one() == (None, ["old"])
        assert db.execute(sa.select(groups)).one() == ("group", ["new"])

        with Operations.context(MigrationContext.configure(db)):
            migration["downgrade"]()
        assert sa.inspect(db).get_table_names() == ["skland_characters"]
        assert db.exec_driver_sql("SELECT id FROM skland_characters").all() == [(2,)]
    engine.dispose()
