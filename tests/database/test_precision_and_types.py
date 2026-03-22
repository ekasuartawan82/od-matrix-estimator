import pytest
import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from od_matrix_app.database.base import Base
from od_matrix_app.database.models import Project, ODMatrix, Zone


@pytest.fixture(scope="function")
def session():
    engine = create_engine("sqlite:///:memory:")
    # Enable FKs
    from sqlalchemy import event, Engine

    @event.listens_for(Engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_precision_loss(session):
    """Verify float64 precision maintained through JSON serialization."""
    p = Project(name="Precision Test")
    session.add(p)
    session.commit()

    # Very small and very large values
    arr = np.array([[1e-15, 1e15], [0.123456789012345, -0.987654321098765]])

    od = ODMatrix(project_id=p.id, matrix_type="precision")
    od.set_matrix_from_numpy(arr)
    session.add(od)
    session.commit()

    retrieved = session.query(ODMatrix).first().get_matrix_as_numpy()

    # Should maintain 15-16 decimal places (float64 precision)
    # Python's json.dumps uses enough precision by default
    np.testing.assert_array_almost_equal(arr, retrieved, decimal=14)


def test_zone_type_refactor(session):
    """Verify is_external property works via zone_type column."""
    p = Project(name="Zone Type Test")
    session.add(p)
    session.commit()

    # Internal zone
    z1 = Zone(project_id=p.id, zone_id=1, zone_type="internal")
    session.add(z1)

    # External zone
    z2 = Zone(project_id=p.id, zone_id=2, zone_type="external")
    session.add(z2)
    session.commit()

    # Refresh to ensure property logic runs on fetched objects
    session.expire_all()
    z1_fetched = session.query(Zone).filter_by(zone_id=1).first()
    z2_fetched = session.query(Zone).filter_by(zone_id=2).first()

    assert z1_fetched.is_external is False
    assert z2_fetched.is_external is True

    # Check serialization
    d = z2_fetched.to_dict()
    assert d["is_external"] is True
    assert d["zone_type"] == "external"
