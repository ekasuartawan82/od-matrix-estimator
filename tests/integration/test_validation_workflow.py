"""
tests/integration/test_validation_workflow.py
End-to-end validation workflow testing.
"""

import pytest
import numpy as np
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from od_matrix_app.database.base import Base
from od_matrix_app.database.models import Project
from od_matrix_app.repositories.project_repository import ProjectRepository
from od_matrix_app.repositories.od_matrix_repository import ODMatrixRepository
from od_matrix_app.repositories.validation_repository import ValidationRepository
from od_matrix_app.utils.validation_adapter import ValidationAdapter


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


def test_complete_validation_workflow(db_session):
    """
    Test complete workflow:
    1. Create project and OD matrix
    2. Simulate Phase 1 validation output
    3. Use adapter to convert to Phase 2 format
    4. Save to database
    5. Query and verify
    """
    # Step 1: Create project and matrix
    project = Project(name="Integration Test")
    db_session.add(project)
    db_session.commit()

    od_repo = ODMatrixRepository(db_session)
    matrix = od_repo.save_from_numpy(
        project.id,
        np.random.rand(10, 10) * 100,
        matrix_type="calibrated",
        method_used="gravity_exponential",
        parameters={"beta": 0.085},
    )
    db_session.commit()

    # Step 2: Simulate Phase 1 validation output
    observed = np.array([850, 1200, 650, 980, 1450, 720, 890, 1100])
    modeled = np.array([831, 1180, 672, 995, 1423, 745, 901, 1085])
    link_ids = list(range(1, 9))
    link_names = [f"Link {i}" for i in link_ids]

    # Step 3: Use adapter
    adapter = ValidationAdapter()
    stats, link_results = adapter.adapt_validation_results(
        observed, modeled, link_ids, link_names
    )

    # Verify adapter output format
    assert "rmse" in stats
    assert "r_squared" in stats
    assert "geh_pass_percentage" in stats
    assert len(link_results) == len(link_ids)
    assert all("geh" in lr for lr in link_results)
    assert all("status" in lr for lr in link_results)

    # Step 4: Save to database
    val_repo = ValidationRepository(db_session)
    validation = val_repo.save_from_stats(matrix.id, stats, link_results)
    db_session.commit()

    # Step 5: Query and verify
    retrieved = val_repo.get_by_od_matrix(matrix.id)
    assert retrieved is not None
    assert retrieved.id == validation.id
    assert retrieved.quality_tier in [1, 2, 3, 4]

    print(f"\nValidation Results:")
    print(f"  RMSE: {retrieved.rmse:.2f}")
    print(f"  R2: {retrieved.r_squared:.4f}")
    print(f"  GEH Pass: {retrieved.geh_pass_percentage:.1f}%")
    print(f"  Quality Tier: {retrieved.quality_tier} - {retrieved.tier_description}")
