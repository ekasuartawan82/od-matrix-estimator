import pytest
import numpy as np
import time
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from od_matrix_app.database.base import Base
from od_matrix_app.database.models import ODMatrix, Project
from od_matrix_app.repositories.od_matrix_repository import ODMatrixRepository
from od_matrix_app.repositories.project_repository import ProjectRepository


@pytest.fixture(scope="function")
def db_session():
    engine = create_engine("sqlite:///:memory:")

    # Enable FKs
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def project_with_matrices(db_session):
    """Fixture ensuring a project exists for testing."""
    project_repo = ProjectRepository(db_session)
    project = Project(name="Test Project Advanced Matrices")
    project_repo.add(project)
    db_session.commit()
    return project


def test_compare_matrices(db_session, project_with_matrices):
    repo = ODMatrixRepository(db_session)
    proj_id = project_with_matrices.id

    # Create Matrix 1 (Base)
    m1_arr = np.array([[0, 100], [50, 0]], dtype=float)
    m1 = repo.save_from_numpy(proj_id, m1_arr, "base")

    # Create Matrix 2 (Changed: +20 to [0,1], -5 to [1,0])
    m2_arr = np.array([[0, 120], [45, 0]], dtype=float)
    m2 = repo.save_from_numpy(proj_id, m2_arr, "scenario_a")

    # Compare
    comparison = repo.compare_matrices(m1.id, m2.id)
    diffs = comparison["differences"]

    assert diffs["cells_changed"] == 2
    assert diffs["cells_increased"] == 1
    assert diffs["cells_decreased"] == 1
    assert diffs["max_abs_diff"] == 20.0
    assert diffs["percent_rmse_m1"] > 0  # Verify new metric exists
    assert comparison["total_changes"] == 2

    # Check cell changes detail
    changes = comparison["cell_changes"]
    assert len(changes) == 2
    # Verify specific changes (order might vary)
    change_map = {(c["i"], c["j"]): c["change"] for c in changes}
    assert change_map[(0, 1)] == 20.0
    assert change_map[(1, 0)] == -5.0


def test_compare_identical_matrices(db_session, project_with_matrices):
    """Verify comparing identical matrices returns zero differences."""
    repo = ODMatrixRepository(db_session)
    proj_id = project_with_matrices.id

    m1 = repo.save_from_numpy(proj_id, np.ones((3, 3)), "base")
    m2 = repo.save_from_numpy(proj_id, np.ones((3, 3)), "copy")

    comparison = repo.compare_matrices(m1.id, m2.id)

    assert comparison["differences"]["cells_changed"] == 0
    assert comparison["differences"]["rmse"] == 0.0
    assert comparison["differences"]["percent_rmse_m1"] == 0.0
    assert len(comparison["cell_changes"]) == 0


def test_compare_with_zeros(db_session, project_with_matrices):
    """Verify handling of matrices with zero values."""
    repo = ODMatrixRepository(db_session)
    proj_id = project_with_matrices.id

    m1 = repo.save_from_numpy(proj_id, np.zeros((2, 2)), "zeros")
    m2 = repo.save_from_numpy(proj_id, np.ones((2, 2)), "ones")

    comparison = repo.compare_matrices(m1.id, m2.id)

    assert comparison["differences"]["cells_changed"] == 4
    assert comparison["differences"]["cells_increased"] == 4
    assert comparison["differences"]["cells_decreased"] == 0
    # Mean of zeros is 0, so percent_rmse_m1 should be 0 (guarded division) or NaN?
    # Logic: if mean=0, return 0.0. Let's check logic implemented.
    assert comparison["differences"]["percent_rmse_m1"] == 0.0


def test_compare_matrices_shape_mismatch(db_session, project_with_matrices):
    repo = ODMatrixRepository(db_session)
    proj_id = project_with_matrices.id

    m1 = repo.save_from_numpy(proj_id, np.zeros((2, 2)), "small")
    m2 = repo.save_from_numpy(proj_id, np.zeros((3, 3)), "large")

    with pytest.raises(ValueError, match="Shapes differ"):
        repo.compare_matrices(m1.id, m2.id)


def test_get_matrices_by_type(db_session, project_with_matrices):
    repo = ODMatrixRepository(db_session)
    proj_id = project_with_matrices.id

    # Create 2 'target' matrices and 1 'base'
    repo.save_from_numpy(proj_id, np.zeros((2, 2)), "target")
    repo.save_from_numpy(proj_id, np.zeros((2, 2)), "base")
    repo.save_from_numpy(proj_id, np.zeros((2, 2)), "target")

    targets = repo.get_matrices_by_type(proj_id, "target")
    assert len(targets) == 2
    assert all(m.matrix_type == "target" for m in targets)

    bases = repo.get_matrices_by_type(proj_id, "base")
    assert len(bases) == 1


def test_get_latest_matrix(db_session, project_with_matrices):
    repo = ODMatrixRepository(db_session)
    proj_id = project_with_matrices.id

    # Create sequence
    m1 = repo.save_from_numpy(proj_id, np.zeros((2, 2)), "iter_1")
    db_session.commit()
    time.sleep(0.1)  # Ensure timestamp diff

    m2 = repo.save_from_numpy(proj_id, np.zeros((2, 2)), "iter_2")
    db_session.commit()
    time.sleep(0.1)

    m3 = repo.save_from_numpy(proj_id, np.zeros((2, 2)), "iter_1")  # New iter_1
    db_session.commit()

    latest_any = repo.get_latest_matrix(proj_id)
    assert latest_any.id == m3.id

    latest_iter2 = repo.get_latest_matrix(proj_id, "iter_2")
    assert latest_iter2.id == m2.id


def test_get_matrix_evolution(db_session, project_with_matrices):
    repo = ODMatrixRepository(db_session)
    proj_id = project_with_matrices.id

    # Create chronological sequence
    m1 = repo.save_from_numpy(
        proj_id, np.full((2, 2), 10), "start", parameters={"beta": 0.1}
    )
    m1.created_at = (
        None  # Let DB set it, but we rely on order of insertion/commit usually
    )

    # Using commit in between to ensure timestamp progression if engine is fast
    db_session.commit()
    time.sleep(0.1)

    m2 = repo.save_from_numpy(
        proj_id, np.full((2, 2), 20), "end", parameters={"beta": 0.2}
    )
    db_session.commit()

    evolution = repo.get_matrix_evolution(proj_id)

    assert len(evolution) == 2
    assert evolution[0]["id"] == m1.id
    assert evolution[0]["parameters"]["beta"] == 0.1
    assert evolution[1]["id"] == m2.id
    assert evolution[1]["parameters"]["beta"] == 0.2
    assert evolution[0]["total_trips"] == 40.0
    assert evolution[1]["total_trips"] == 80.0
