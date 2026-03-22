import pytest
import numpy as np
import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError
from od_matrix_app.database.base import Base
from od_matrix_app.database.models import Project, Zone, ODMatrix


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


def test_cascade_delete_enforcement(session):
    """Verify that deleting a Project deletes its Zones."""
    p = Project(name="Cascade Test")
    session.add(p)
    session.commit()

    z = Zone(project_id=p.id, zone_id=1, name="Z1")
    session.add(z)
    session.commit()

    # Delete project
    session.delete(p)
    session.commit()

    # Zone should be gone
    assert session.query(Zone).count() == 0


def test_fk_constraint_violation(session):
    """Verify that creating Zone for non-existent Project fails."""
    z = Zone(project_id=999, zone_id=1, name="Orphan")
    session.add(z)

    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_numpy_json_edge_cases(session):
    """Test serialization of NaN and Inf."""
    p = Project(name="Edge Case Proj")
    session.add(p)
    session.commit()

    # Create matrix with NaN and Inf
    arr = np.array([[1.0, np.nan], [np.inf, 0.0]])

    od = ODMatrix(project_id=p.id, matrix_type="test")
    od.set_matrix_from_numpy(arr)
    session.add(od)
    session.commit()

    # Retrieve
    fetched = session.query(ODMatrix).first()
    retrieved = fetched.get_matrix_as_numpy()

    # Check NaN handling (np.nan != np.nan, so need isnan check)
    assert np.isnan(retrieved[0, 1])
    assert np.isinf(retrieved[1, 0])

    # Verify Total Trips calculation uses nansum logic
    # 1.0 + 0.0 = 1.0 (Nan ignored, Inf might skew result depending on logic)
    # nansum treats Nan as 0. Inf is Inf.
    assert fetched.total_trips == float("inf")


def test_large_matrix_performance(session):
    """Sanity check for 100x100 matrix."""
    p = Project(name="Large Matrix")
    session.add(p)
    session.commit()

    large_arr = np.random.rand(100, 100)
    od = ODMatrix(project_id=p.id, matrix_type="large")
    od.set_matrix_from_numpy(large_arr)
    session.add(od)
    session.commit()

    fetched = session.query(ODMatrix).filter_by(matrix_type="large").first()
    retrieved = fetched.get_matrix_as_numpy()

    assert retrieved.shape == (100, 100)
    assert np.allclose(large_arr, retrieved)
