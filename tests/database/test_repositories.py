import pytest
import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from od_matrix_app.database.base import Base
from od_matrix_app.database.models import Project, Zone
from od_matrix_app.repositories.project_repository import ProjectRepository
from od_matrix_app.repositories.zone_repository import ZoneRepository


@pytest.fixture(scope="function")
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_project_repo(session):
    repo = ProjectRepository(session)
    p1 = Project(name="Test Project A", status="draft")
    p2 = Project(name="Test Project B", status="calibrated")
    repo.add(p1)
    repo.add(p2)
    session.commit()

    assert repo.get_by_name("Test Project A").id == p1.id
    assert len(repo.search_by_name("Test")) == 2
    assert len(repo.get_by_status("calibrated")) == 1

    updated = repo.update_status(p1.id, "archived")
    assert updated.status == "archived"
    assert repo.get_by_id(p1.id).status == "archived"


def test_zone_repo(session):
    p_repo = ProjectRepository(session)
    z_repo = ZoneRepository(session)

    proj = Project(name="ZoneProj")
    p_repo.add(proj)
    session.commit()

    z1 = Zone(project_id=proj.id, zone_id=10, production=100, attraction=90)
    z2 = Zone(project_id=proj.id, zone_id=20, production=200, attraction=210)
    z_repo.add(z1)
    z_repo.add(z2)
    session.commit()

    zones = z_repo.get_by_project(proj.id)
    assert len(zones) == 2
    assert zones[0].zone_id == 10

    P = z_repo.get_productions_vector(proj.id)
    expected_P = np.array([100.0, 200.0])
    np.testing.assert_array_equal(P, expected_P)

    # Validations
    res = z_repo.validate_balance(proj.id)
    assert res["total_production"] == 300.0
    assert res["total_attraction"] == 300.0
    assert res["balanced"] == True

    # Update
    new_P = np.array([150.0, 250.0])
    new_A = np.array([150.0, 250.0])
    z_repo.update_productions_attractions(proj.id, new_P, new_A)
    session.commit()

    z1_new = z_repo.get_by_zone_number(proj.id, 10)
    assert z1_new.production == 150.0
