"""
examples/magelang_persistence_demo.py
Integration Demo for Phase 2 Week 1.
"""

import logging
import numpy as np
import os
from od_matrix_app.database.base import init_database, get_session, db_manager
from od_matrix_app.repositories.project_repository import ProjectRepository
from od_matrix_app.repositories.zone_repository import ZoneRepository
from od_matrix_app.repositories.od_matrix_repository import ODMatrixRepository
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import (
    Project,
    Zone,
    NetworkNode,
    NetworkLink,
)  # Added Network models
from od_matrix_app.computational_engine.gravity_model import GravityModel, ImpedanceType

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(message)s")
logger = logging.getLogger(__name__)

DB_PATH = "magelang_persistence_demo.db"


def main():
    logger.info("Step 1: Initializing Database...")
    init_database(DB_PATH)
    # db_manager.create_tables() # Create schema - UnitOfWork handles this implicitly or it's done once

    # Unit of Work Context
    with UnitOfWork() as uow:
        # Check if project exists
        PROJECT_NAME = "Magelang Setup"
        project_repo = uow.projects
        project = project_repo.get_by_name(PROJECT_NAME)

        if not project:
            logger.info("Creating new project...")
            project = uow.projects.add(
                Project(
                    name=PROJECT_NAME,
                    location="Magelang",
                    description="Persistence Demo",
                    status="draft",
                )
            )

            # Add Zones (Simulated Magelang)
            logger.info("Adding Zones...")
            zones_data = [
                (1, "Zona 1 (Internal)", 2000, 1500),
                (2, "Zona 2 (Internal)", 1500, 1800),
                (3, "Zona 3 (External)", 3000, 3200),  # Cordon
            ]

            for z_id, name, p, a in zones_data:
                z = Zone(
                    project_id=project.id,
                    zone_id=z_id,
                    name=name,
                    production=p,
                    attraction=a,
                )
                uow.zones.add(z)

            # Add Synthetic Network (Direct session access as no repo for Network yet)
            logger.info("Adding Synthetic Network...")
            # Nodes
            n1 = NetworkNode(
                project_id=project.id, node_id=1, x=0, y=0, is_centroid=True
            )
            n2 = NetworkNode(
                project_id=project.id, node_id=2, x=10, y=0, is_centroid=False
            )
            n3 = NetworkNode(
                project_id=project.id, node_id=3, x=20, y=0, is_centroid=True
            )
            uow.session.add_all([n1, n2, n3])
            uow.session.flush()  # Get IDs

            # Links
            l1 = NetworkLink(
                project_id=project.id,
                source_node_id=n1.id,
                target_node_id=n2.id,
                length=10,
                capacity=2000,
                lanes=2,
                name="Link 1-2",
            )
            l2 = NetworkLink(
                project_id=project.id,
                source_node_id=n2.id,
                target_node_id=n3.id,
                length=10,
                capacity=2000,
                lanes=2,
                name="Link 2-3",
            )
            uow.session.add_all([l1, l2])

            uow.commit()  # Commit initial setup
            logger.info("Project and Network persisted.")
        else:
            logger.info(f"Loaded existing project: {project.name} (ID: {project.id})")

        # Load Data for Computation
        logger.info("Loading vectors from database...")
        P = uow.zones.get_productions_vector(project.id)
        A = uow.zones.get_attractions_vector(project.id)

        logger.info(f"P: {P}")
        logger.info(f"A: {A}")

        # Synthetic Cost Matrix
        n = len(P)
        cost_matrix = np.array([[0, 10, 20], [10, 0, 15], [20, 15, 0]])

        # Run Gravity Model
        logger.info("Running Gravity Model...")
        gm = GravityModel(ImpedanceType.EXPONENTIAL)
        beta = 0.1
        matrix, info = gm.run(P, A, cost_matrix, beta)

        logger.info(f"Gravity Model Converged: {info['converged']}")
        logger.info(f"Total Trips: {np.sum(matrix):.0f}")

        # Save Result
        logger.info("Saving OD Matrix to database...")
        saved_matrix = uow.od_matrices.save_from_numpy(
            project_id=project.id,
            matrix=matrix,
            matrix_type="prior",
            method_used="gravity_exponential",
            parameters={"beta": beta, "cost_fn": "exponential"},
        )
        uow.commit()

        logger.info(f"Saved Matrix ID: {saved_matrix.id}")

        # Verification: Retrieve
        logger.info("Verifying persistence...")
        # Note: In same UoW, session cache might return object without query.
        # Ideally verify in new UoW/Session or clear cache.
        # But for demo purposes this is fine.
        retrieved = uow.od_matrices.get_matrix_as_numpy(saved_matrix.id)

        if np.allclose(matrix, retrieved):
            logger.info("SUCCESS: Retrieved matrix matches computed matrix.")
        else:
            logger.error("FAILURE: Data corruption detected.")

        # Count matrices
        matrices = uow.od_matrices.get_by_project(project.id)
        logger.info(f"Total OD Matrices stored for project: {len(matrices)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        import traceback

        traceback.print_exc()
