"""
example_complete_workflow.py
Complete example demonstrating persistence layer usage.
"""

import numpy as np
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    """
    Complete workflow example:
    1. Initialize database
    2. Create project with zones
    3. Run calibration
    4. Save results
    5. Query and analyze
    """

    # ========== STEP 1: Initialize Database ==========
    from database.base import init_database
    from database.migration_manager import ensure_database_up_to_date

    db_path = "example_od_matrix.db"
    db_url = f"sqlite:///{db_path}"

    logger.info("Initializing database...")
    ensure_database_up_to_date(db_url)
    init_database(db_path)

    # ========== STEP 2: Create Project ==========
    from repositories.unit_of_work import UnitOfWork
    from database.models import Project, Zone

    with UnitOfWork() as uow:
        logger.info("Creating project...")

        project = Project(
            name="Example Magelang Study",
            location="Magelang, Jawa Tengah",
            project_type="residential",
            analysis_year=2025,
            analysis_period="peak_hour",
            created_by="Example User",
        )

        project = uow.projects.add(project)
        uow.commit()

        project_id = project.id
        logger.info(f"Created project ID: {project_id}")

    # ========== STEP 3: Add Zones ==========
    with UnitOfWork() as uow:
        logger.info("Adding zones...")

        zone_data = [
            {
                "number": 1,
                "name": "Zona 1 (Internal)",
                "production": 2642,
                "attraction": 2223,
            },
            {
                "number": 2,
                "name": "Zona 2 (Utara)",
                "production": 1847,
                "attraction": 1956,
            },
            {
                "number": 3,
                "name": "Zona 3 (Timur)",
                "production": 1523,
                "attraction": 1678,
            },
        ]

        for zd in zone_data:
            zone = Zone(
                project_id=project_id,
                zone_number=zd["number"],
                name=zd["name"],
                zone_type="internal" if zd["number"] == 1 else "external",
                production=zd["production"],
                attraction=zd["attraction"],
                production_method="cordon_count",
                attraction_method="cordon_count",
            )
            uow.zones.add(zone)

        uow.commit()
        logger.info(f"Added {len(zone_data)} zones")

    # ========== STEP 4: Run Calibration ==========
    logger.info("Running calibration...")

    # Import computational engine
    from gravity_model import GravityModel
    from furness_balancing import FurnessBalancing

    with UnitOfWork() as uow:
        # Get zone data
        O = uow.zones.get_productions_vector(project_id)
        D = uow.zones.get_attractions_vector(project_id)

        # Create simple cost matrix (would normally load from data)
        n_zones = len(O)
        cost_matrix = np.array([[0, 10, 15], [10, 0, 12], [15, 12, 0]])

        # Run gravity model
        gravity = GravityModel(impedance_function="exponential")
        beta = 0.1

        od_matrix = gravity.estimate(
            origins=O, destinations=D, cost_matrix=cost_matrix, beta=beta
        )

        # Balance
        balancer = FurnessBalancing()
        od_matrix = balancer.balance(od_matrix, O, D)

        logger.info(
            f"Generated OD matrix: {od_matrix.shape}, total trips: {od_matrix.sum():.0f}"
        )

        # Save OD matrix
        saved_matrix = uow.od_matrices.save_from_numpy(
            project_id=project_id,
            matrix=od_matrix,
            matrix_type="prior",
            method_used="gravity_exponential",
            parameters={
                "beta": beta,
                "cost_measure": "time",
                "impedance_function": "exponential",
            },
            cost_matrix=cost_matrix,
        )

        uow.commit()

        matrix_id = saved_matrix.id
        logger.info(f"Saved OD matrix ID: {matrix_id}")

    # ========== STEP 5: Save Validation Results ==========
    with UnitOfWork() as uow:
        logger.info("Saving validation results...")

        # Create synthetic validation results
        validation_stats = {
            "rmse": 125.5,
            "r_squared": 0.92,
            "geh_pass_count": 17,
            "geh_pass_rate": 85.0,
            "geh_avg": 3.2,
            "geh_max": 7.8,
            "mean_observed": 1500.0,
        }

        link_results = [
            {
                "link_id": 1,
                "link_name": "Link 1",
                "observed": 1500,
                "modeled": 1480,
                "error": -20,
                "geh": 0.52,
                "status": "pass",
            },
            # ... more links
        ]

        validation = uow.validations.save_from_stats(
            od_matrix_id=matrix_id,
            validation_stats=validation_stats,
            link_results=link_results,
        )

        uow.commit()

        logger.info(
            f"Saved validation - Tier {validation.quality_tier}: {validation.tier_description}"
        )

    # ========== STEP 6: Query and Analyze ==========
    with UnitOfWork() as uow:
        logger.info("\n" + "=" * 60)
        logger.info("ANALYSIS SUMMARY")
        logger.info("=" * 60)

        # Get project
        project = uow.projects.get_by_id(project_id)
        logger.info(f"\nProject: {project.name}")
        logger.info(f"Location: {project.location}")
        logger.info(f"Status: {project.status}")

        # Get zones
        zones = uow.zones.get_by_project(project_id)
        logger.info(f"\nZones: {len(zones)}")
        for zone in zones:
            logger.info(
                f"  {zone.name}: P={zone.production:.0f}, A={zone.attraction:.0f}"
            )

        # Check balance
        balance = uow.zones.validate_balance(project_id)
        logger.info(f"\nTrip Balance:")
        logger.info(f"  Total Production: {balance['total_production']:.0f}")
        logger.info(f"  Total Attraction: {balance['total_attraction']:.0f}")
        logger.info(f"  Balanced: {balance['balanced']}")

        # Get OD matrix info
        matrices = uow.od_matrices.get_by_project(project_id)
        logger.info(f"\nOD Matrices: {len(matrices)}")
        for matrix in matrices:
            logger.info(f"  Type: {matrix.matrix_type}, Method: {matrix.method_used}")
            logger.info(f"    Total trips: {matrix.total_trips:.0f}")
            logger.info(f"    Parameters: {matrix.parameters}")

        # Get validation
        validation = uow.validations.get_by_od_matrix(matrix_id)
        logger.info(f"\nValidation Results:")
        logger.info(
            f"  Quality Tier: {validation.quality_tier} - {validation.tier_description}"
        )
        logger.info(f"  RMSE: {validation.rmse:.2f}")
        logger.info(f"  R²: {validation.r_squared:.3f}")
        logger.info(f"  GEH Pass: {validation.geh_pass_percentage:.1f}%")

        logger.info("\n" + "=" * 60)

    logger.info(f"\nDatabase saved to: {db_path}")
    logger.info("Example complete!")


if __name__ == "__main__":
    main()
