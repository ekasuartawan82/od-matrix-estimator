"""
tests/database/test_calibration_repository.py
Tests for calibration repository functionality.
"""

import pytest
import numpy as np
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from od_matrix_app.database.base import Base
from od_matrix_app.database.models import Project, CalibrationHistory
from od_matrix_app.repositories.calibration_repository import CalibrationRepository
from od_matrix_app.repositories.project_repository import ProjectRepository


@pytest.fixture(scope="function")
def db_session():
    """Create in-memory database for testing."""
    engine = create_engine("sqlite:///:memory:")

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
def project(db_session):
    repo = ProjectRepository(db_session)
    p = Project(name="Calibration Test Project")
    repo.add(p)
    db_session.commit()
    return p


def test_save_calibration_run(db_session, project):
    """Test saving complete calibration run."""
    repo = CalibrationRepository(db_session)

    # Simulate calibration with 30 beta values
    # Use linspace or explicit loop to hit 0.08
    tested_values = []
    # 0.01 to 0.30
    steps = [round(x, 2) for x in np.linspace(0.01, 0.30, 30)]

    for beta in steps:
        rmse = 500 + 10000 * (beta - 0.08) ** 2
        r2 = 0.95 - 10 * (beta - 0.08) ** 2
        geh_pass = 85.0 - 500 * (beta - 0.08) ** 2

        tested_values.append(
            {
                "parameter": float(beta),
                "rmse": float(rmse),
                "r2": float(max(0, min(1, r2))),
                "geh_pass": float(max(0, min(100, geh_pass))),
            }
        )

    # Save with 0.08 (which is in steps)
    calibration = repo.save_calibration_run(
        project_id=project.id,
        impedance_function="exponential",
        cost_measure="time",
        tested_values=tested_values,
        optimal_parameter=0.08,
    )
    db_session.commit()

    assert calibration.id is not None
    assert calibration.optimal_parameter == 0.08
    assert calibration.optimal_rmse == 500.0  # Exact match for vertex


def test_save_calibration_run_consistent(db_session, project):
    repo = CalibrationRepository(db_session)
    tested_values = []
    # Create specific values (use exact floats)
    for b in [0.01, 0.02, 0.03]:
        tested_values.append(
            {"parameter": b, "rmse": 100.0, "r2": 0.5, "geh_pass": 50.0}
        )

    # Save with 0.02
    cal = repo.save_calibration_run(
        project_id=project.id,
        impedance_function="power",
        cost_measure="dist",
        tested_values=tested_values,
        optimal_parameter=0.02,
    )
    db_session.commit()

    assert cal.optimal_parameter == 0.02


def test_get_by_project(db_session, project):
    repo = CalibrationRepository(db_session)
    tested = [{"parameter": 0.1, "rmse": 10, "r2": 0.9, "geh_pass": 90}]

    # Save 2 runs
    repo.save_calibration_run(project.id, "exp", "time", tested, 0.1)
    db_session.commit()  # Commit to get ID

    # Check deterministic ordering by ID desc (Repo uses id desc)
    repo.save_calibration_run(project.id, "power", "time", tested, 0.1)
    db_session.commit()

    runs = repo.get_by_project(project.id)
    assert len(runs) == 2
    # Latest loaded first. 'power' was saved second (higher ID/Time), so it should be first.
    assert runs[0].impedance_function == "power"
    assert runs[1].impedance_function == "exp"


def test_get_latest(db_session, project):
    repo = CalibrationRepository(db_session)
    tested = [{"parameter": 0.1, "rmse": 10, "r2": 0.9, "geh_pass": 90}]

    repo.save_calibration_run(project.id, "run1", "time", tested, 0.1)
    db_session.commit()

    repo.save_calibration_run(project.id, "run2", "time", tested, 0.1)
    db_session.commit()

    latest = repo.get_latest(project.id)
    assert latest.impedance_function == "run2"


def test_get_calibration_curve(db_session, project):
    repo = CalibrationRepository(db_session)
    tested = [
        {"parameter": 0.1, "rmse": 100, "r2": 0.1, "geh_pass": 10},
        {"parameter": 0.2, "rmse": 50, "r2": 0.5, "geh_pass": 50},
        {"parameter": 0.3, "rmse": 200, "r2": 0.2, "geh_pass": 20},
    ]

    cal = repo.save_calibration_run(project.id, "test", "time", tested, 0.2)
    db_session.commit()

    curve = repo.get_calibration_curve(cal.id)
    assert len(curve["parameters"]) == 3
    assert curve["optimal_parameter"] == 0.2
    # 0.2 is at index 1
    assert curve["optimal_index"] == 1


def test_get_by_function_type(db_session, project):
    """Test filtering by impedance function."""
    repo = CalibrationRepository(db_session)
    tested = [{"parameter": 0.1, "rmse": 10, "r2": 0.9, "geh_pass": 90}]

    # Save 3 calibrations: 2 exponential, 1 power
    repo.save_calibration_run(project.id, "exponential", "time", tested, 0.1)
    repo.save_calibration_run(project.id, "power", "time", tested, 0.1)
    repo.save_calibration_run(project.id, "exponential", "time", tested, 0.1)
    db_session.commit()

    # Query exponential only
    exp_runs = repo.get_by_function_type(project.id, "exponential")
    assert len(exp_runs) == 2
    assert all(r.impedance_function == "exponential" for r in exp_runs)
    # Check ordering (id desc/time desc) -> latest created exp run first
    assert exp_runs[0].id > exp_runs[1].id

    # Query power only
    pow_runs = repo.get_by_function_type(project.id, "power")
    assert len(pow_runs) == 1
    assert pow_runs[0].impedance_function == "power"


def test_optimal_parameter_missing_error(db_session, project):
    repo = CalibrationRepository(db_session)
    tested = [{"parameter": 0.1, "rmse": 10, "r2": 0.9, "geh_pass": 90}]

    with pytest.raises(ValueError, match="not found"):
        repo.save_calibration_run(project.id, "test", "time", tested, 0.99)
