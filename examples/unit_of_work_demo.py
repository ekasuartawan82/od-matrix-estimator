"""
Unit of Work Pattern Demonstration
===================================

Shows complete workflow using UnitOfWork for atomic operations.
"""

import sys
import os
import numpy as np

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import Project, Zone
from od_matrix_app.database.base import init_database, db_manager


def main():
    print("=" * 70)
    print("UNIT OF WORK PATTERN DEMONSTRATION")
    print("=" * 70)

    # Initialize database
    db_file = "uow_demo.db"
    if os.path.exists(db_file):
        os.remove(db_file)
    init_database(f"sqlite:///{db_file}")
    db_manager.create_tables()

    # Scenario 1: Successful Transaction
    print("\n📊 SCENARIO 1: Successful Multi-Repository Transaction")
    print("-" * 70)

    try:
        with UnitOfWork() as uow:
            print("Creating project...")
            project = uow.projects.add(
                Project(
                    name="Magelang Andalalin Study",
                    location="Magelang, Jawa Tengah",
                    analysis_year=2024,
                    project_type="residential",
                )
            )
            print(f"  ✓ Project created: ID={project.id}")

            print("\nAdding zones...")
            zones = []
            for i in range(1, 4):
                zone = Zone(
                    project_id=project.id,
                    zone_id=i,
                    name=f"Zona {i}",
                    production=100 * i,
                    attraction=90 * i,
                )
                zones.append(uow.zones.add(zone))
            print(f"  ✓ Added {len(zones)} zones")

            print("\nSaving OD matrix...")
            od_matrix = np.array([[0, 50, 30], [45, 0, 35], [25, 40, 0]])
            matrix = uow.od_matrices.save_from_numpy(
                project_id=project.id,
                matrix=od_matrix,
                matrix_type="prior",
                method_used="gravity_exponential",
                parameters={"beta": 0.085},
            )
            print(f"  ✓ OD matrix saved: ID={matrix.id}")

            print("\nCommitting all changes...")
            uow.commit()
            print("  ✓ All changes committed atomically!")

    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback

        traceback.print_exc()

    # Verify persistence
    print("\n🔍 VERIFICATION: Checking Persistence")
    print("-" * 70)
    with UnitOfWork() as uow:
        projects = uow.projects.get_all()
        print(f"  Projects in database: {len(projects)}")

        if projects:
            project = projects[0]
            zones = uow.zones.get_by_project(project.id)
            print(f"  Zones for project: {len(zones)}")

            matrices = uow.od_matrices.get_by_project(project.id)
            print(f"  OD matrices: {len(matrices)}")

    # Scenario 2: Failed Transaction with Rollback
    print("\n\n❌ SCENARIO 2: Failed Transaction with Automatic Rollback")
    print("-" * 70)

    try:
        with UnitOfWork() as uow:
            print("Creating project...")
            project = uow.projects.add(
                Project(
                    name="This Will Be Rolled Back",
                    location="Nowhere",
                    analysis_year=2024,
                )
            )
            print(f"  ✓ Project created: ID={project.id}")

            print("\nAdding zone...")
            zone = Zone(
                project_id=project.id,
                zone_id=1,
                name="Zone 1",
                production=100,
                attraction=90,
            )
            uow.zones.add(zone)
            print("  ✓ Zone added")

            print("\nSimulating error...")
            raise ValueError("Simulated database constraint violation!")

            # This will never execute
            uow.commit()

    except ValueError as e:
        print(f"  ✗ Error caught: {e}")
        print("  → Automatic rollback occurred!")

    # Verify rollback
    print("\n🔍 VERIFICATION: Checking Rollback")
    print("-" * 70)
    with UnitOfWork() as uow:
        projects = uow.projects.get_all()
        print(f"  Projects in database: {len(projects)}")
        print(f"  → Expected: 1 (Original project only)")
        if len(projects) == 1 and projects[0].name == "Magelang Andalalin Study":
            print("  ✅ ROLLBACK CONFIRMED")
        else:
            print("  ❌ ROLLBACK FAILED")

    # Scenario 3: Manual Rollback
    print("\n\n🔄 SCENARIO 3: Manual Rollback")
    print("-" * 70)

    with UnitOfWork() as uow:
        print("Adding temporary project...")
        temp_project = uow.projects.add(
            Project(name="Temporary Project", location="Temp", analysis_year=2024)
        )
        print(f"  ✓ Project created: ID={temp_project.id}")

        print("\nManual rollback called...")
        uow.rollback()
        print("  ✓ Changes discarded")

        print("\nAdding final project...")
        final_project = uow.projects.add(
            Project(name="Final Project", location="Final", analysis_year=2024)
        )
        print(f"  ✓ Project created: ID={final_project.id}")

        print("\nCommitting...")
        uow.commit()
        print("  ✓ Only final project committed")

    # Final verification
    print("\n\n✅ FINAL STATE")
    print("=" * 70)
    with UnitOfWork() as uow:
        projects = uow.projects.get_all()
        print(f"Total projects: {len(projects)}")
        for p in projects:
            print(f"  • {p.name} ({p.location})")

    print("\n" + "=" * 70)
    print("✅ UNIT OF WORK DEMONSTRATION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
