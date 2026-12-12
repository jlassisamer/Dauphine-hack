import os
import subprocess
import sys
import uuid
from pathlib import Path

from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sanad.config import Settings
from sanad.database import Base, Database, DonationRow


def test_alembic_upgrade_and_downgrade_on_clean_database():
    root = Path(__file__).resolve().parents[1]
    db_path = root / f"migration_test_{uuid.uuid4().hex}.db"
    env = {**os.environ, "SANAD_DATABASE_URL": f"sqlite+pysqlite:///{db_path.as_posix()}"}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=root, env=env, check=True)
    tables = set(inspect(create_engine(env["SANAD_DATABASE_URL"])).get_table_names())
    assert {"users", "pharmacies", "medications", "assistance_requests", "donations", "allocations", "security_audit_events"} <= tables
    subprocess.run([sys.executable, "-m", "alembic", "downgrade", "base"], cwd=root, env=env, check=True)
    assert "users" not in set(inspect(create_engine(env["SANAD_DATABASE_URL"])).get_table_names())


def test_transaction_rolls_back_when_a_database_constraint_fails():
    db_path = Path(__file__).resolve().parents[1] / f"transaction_test_{uuid.uuid4().hex}.db"
    database = Database(Settings(database_url=f"sqlite+pysqlite:///{db_path.as_posix()}"))
    Base.metadata.create_all(database.engine)
    with database.transaction() as session:
        session.add(DonationRow(donation_id="DON-ROLLBACK-1", donor_label="Test", amount_tnd=20, remaining_tnd=20, status="confirmed", payment_reference="PAY-UNIQUE"))
    try:
        with database.transaction() as session:
            session.add(DonationRow(donation_id="DON-ROLLBACK-2", donor_label="Test", amount_tnd=20, remaining_tnd=20, status="confirmed", payment_reference="PAY-UNIQUE"))
    except IntegrityError:
        pass
    else:
        raise AssertionError("Expected unique payment-reference constraint to reject duplicate")
    with database.transaction() as session:
        assert len(session.scalars(select(DonationRow)).all()) == 1
