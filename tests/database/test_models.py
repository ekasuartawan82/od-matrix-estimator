import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from od_matrix_app.database.base import Base
from od_matrix_app.database.base import Base
from od_matrix_app.database.models import (
    Project,
    Zone,
    NetworkNode,
    NetworkLink,
    TrafficCount,
    ODMatrix,
    ValidationResult,
    CostMatrix,
)
import numpy as np
import pytest


# Use SQLite memory DB for testing
@pytest.fixture(scope="function")
def session():
    engine = create_engine("sqlite:///:memory:")
    # Enable FK
    event_listens = False
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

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


def test_create_project(session):
    project = Project(name="Test Project", location="Test Loc")
    session.add(project)
    session.commit()

    p = session.query(Project).filter_by(name="Test Project").first()
    assert p is not None
    assert p.id == 1
    assert p.location == "Test Loc"


def test_zone_foreign_key(session):
    # Try to create zone without project -> Should fail (if using raw SQL or robust session checks, but SA usually catches at flush)
    pass  # SQLAlchemy might error at commit or flush.

    # Proper creation
    project = Project(name="P1")
    session.add(project)
    session.commit()

    zone = Zone(project_id=project.id, zone_id=101, name="Z1", production=100)
    session.add(zone)
    session.commit()

    z = session.query(Zone).filter_by(zone_id=101).first()
    assert z.project.name == "P1"
    assert z.production == 100.0


def test_network_relationships(session):
    project = Project(name="NetProj")
    session.add(project)
    session.commit()

    n1 = NetworkNode(project_id=project.id, node_id=1, x=0, y=0)
    n2 = NetworkNode(project_id=project.id, node_id=2, x=10, y=10)
    session.add_all([n1, n2])
    session.commit()

    l1 = NetworkLink(
        project_id=project.id, source_node_id=n1.id, target_node_id=n2.id, name="Link1"
    )
    session.add(l1)
    session.commit()

    assert len(n1.outgoing_links) == 1
    assert n1.outgoing_links[0].name == "Link1"
    assert len(n2.incoming_links) == 1


def test_cascade_delete(session):
    project = Project(name="DeleteMe")
    session.add(project)
    session.commit()

    z = Zone(project_id=project.id, zone_id=1)
    session.add(z)
    session.commit()

    # Delete project
    session.delete(project)
    session.commit()

    # Zone should be gone
    assert session.query(Zone).count() == 0


def test_od_matrix_numpy(session):
    project = Project(name="M3")
    session.add(project)
    session.commit()

    matrix = np.array([[0, 10], [5, 0]])
    od = ODMatrix(project_id=project.id, matrix_type="prior")
    od.set_matrix_from_numpy(matrix)
    session.add(od)
    session.commit()

    fetched = session.query(ODMatrix).first()
    assert fetched.total_trips == 15.0

    retrieved = fetched.get_matrix_as_numpy()
    np.testing.assert_array_equal(matrix, retrieved)


def test_validation_tier(session):
    project = Project(name="ValProj")
    session.add(project)
    session.commit()

    od = ODMatrix(project_id=project.id, matrix_type="target", matrix_data="[]")
    session.add(od)
    session.commit()

    v1 = ValidationResult(od_matrix_id=od.id, geh_pass_percentage=90.0)
    assert "Tier 1" in v1.tier_description

    v4 = ValidationResult(od_matrix_id=od.id, geh_pass_percentage=10.0)
    assert "Tier 4" in v4.tier_description


def test_cost_matrix(session):
    project = Project(name="CostProj")
    session.add(project)
    session.commit()

    cm = CostMatrix(
        project_id=project.id, matrix_type="time", matrix_data="[[0,1],[1,0]]"
    )
    session.add(cm)
    session.commit()

    assert cm.is_derived == False
