"""
examples/complete_calibration_with_history.py
Integration demo showing systematic calibration with history persistence.
"""

import sys
import os
import numpy as np

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from od_matrix_app.database.base import DatabaseManager, db_manager
from od_matrix_app.database.models import Project
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.utils.validation_adapter import ValidationAdapter


def run_calibration_demo():
    print("═══════════════════════════════════════════════════════════════")
    print("      CALIBRATION WITH HISTORY PERSISTENCE DEMO")
    print("═══════════════════════════════════════════════════════════════\n")

    # Setup database
    db_file = "calibration_demo_uow.db"
    if os.path.exists(db_file):
        os.remove(db_file)

    db_manager.initialize(f"sqlite:///{db_file}")
    db_manager.create_tables()

    try:
        with UnitOfWork() as uow:
            # 1. Create Project
            project = uow.projects.add(
                Project(
                    name="Calibration History Demo (UoW)",
                    location="Magelang Synthetic",
                    description="Demo of Day 9 UnitOfWork",
                )
            )
            print(f"[1] Created Project: {project.name} (ID: {project.id})")

            # 2. Simulate systematic parameter search (The "Calibration Loop")
            print("\n[2] Running systematic calibration loop...")

            impedance_function = "exponential"
            cost_measure = "time"
            tested_values = []

            # True optimal is around 0.12 in our synthetic world
            optimal_beta = 0.12
            betas = np.linspace(0.01, 0.30, 30)

            print(
                f"    Testing {len(betas)} parameter values ({betas[0]:.2f} - {betas[-1]:.2f})"
            )

            for beta in betas:
                dist = abs(beta - optimal_beta)
                rmse = 400.0 + 50000.0 * (dist**2)
                r2 = 0.92 - 10.0 * (dist**2)
                r2 = max(0, min(1, r2))
                geh_pass = 88.0 - 500.0 * (dist**2)
                geh_pass = max(0, min(100, geh_pass))

                tested_values.append(
                    {
                        "parameter": float(beta),
                        "rmse": float(rmse),
                        "r2": float(r2),
                        "geh_pass": float(geh_pass),
                    }
                )

            print("    Loop complete.")

            # 3. Determine Optimal Parameter
            optimal_entry = min(tested_values, key=lambda x: x["rmse"])
            best_beta = optimal_entry["parameter"]

            print(f"\n[3] Optimal Parameter Selected: {best_beta:.3f}")
            print(f"    RMSE: {optimal_entry['rmse']:.1f}")
            print(f"    R2: {optimal_entry['r2']:.3f}")
            print(f"    GEH Pass: {optimal_entry['geh_pass']:.1f}%")

            # 4. Generate and Save Optimal OD Matrix
            print("\n[4] Saving Optimal OD Matrix...")
            matrix_data = np.random.rand(5, 5) * 100

            optimal_matrix = uow.od_matrices.save_from_numpy(
                project_id=project.id,
                matrix=matrix_data,
                matrix_type="calibrated",
                method_used=impedance_function,
                parameters={"beta": best_beta, "cost": cost_measure},
            )
            print(f"    Saved OD Matrix ID: {optimal_matrix.id}")

            # 5. Persist Calibration History
            print("\n[5] Saving Calibration History...")
            history = uow.calibrations.save_calibration_run(
                project_id=project.id,
                impedance_function=impedance_function,
                cost_measure=cost_measure,
                tested_values=tested_values,
                optimal_parameter=best_beta,
                selected_od_matrix_id=optimal_matrix.id,
            )
            print(f"    Saved Calibration History ID: {history.id}")

            # Commit everything
            uow.commit()

            # Store ID for next block
            project_id = project.id
            project_name = project.name

        # 6. Verify Retrieval (New Context)
        print("\n[6] Verifying Data Retrieval...")
        with UnitOfWork() as uow:
            retrieved_hist = uow.calibrations.get_latest(project_id)
            curve_data = uow.calibrations.get_calibration_curve(retrieved_hist.id)

            print("\n═══════════════════════════════════════════════════════════════")
            print("                   CALIBRATION SUMMARY REPORT")
            print("═══════════════════════════════════════════════════════════════")
            print(f"Project: {project_name}")
            print(f"Function: {retrieved_hist.impedance_function.capitalize()}")
            print(f"Tested: {len(curve_data['parameters'])} iterations")
            print(
                f"Optimal Beta: {curve_data['optimal_parameter']:.3f} (Index {curve_data['optimal_index']})"
            )
            print("-" * 60)
            print("Calibration Curve Snippet (RMSE):")

            for i, (p, r) in enumerate(
                zip(curve_data["parameters"], curve_data["rmse"])
            ):
                if (
                    i < 3
                    or i > len(curve_data["parameters"]) - 4
                    or i == curve_data["optimal_index"]
                ):
                    marker = " << OPTIMAL" if i == curve_data["optimal_index"] else ""
                    print(f"  Beta={p:.3f}: RMSE={r:.1f}{marker}")
                elif i == 3:
                    print("  ...")

            print("═══════════════════════════════════════════════════════════════")

    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        raise


if __name__ == "__main__":
    run_calibration_demo()
