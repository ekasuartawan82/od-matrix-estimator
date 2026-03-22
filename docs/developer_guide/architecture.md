# System Architecture

## Overview

The OD Matrix Correction Application follows a **Layered Architecture** pattern, enforcing strict separation of concerns between the UI, Business Logic (Services), Computational Core, and Data Persistence.

## Layers

### 1. Presentation Layer (UI)
- **Technology:** PyQt6
- **Responsibility:** User interaction, visualization, input validation.
- **Location:** `od_matrix_app/ui/`
- **Key Components:**
  - `MainWindow`: Orchestrator.
  - `ProjectDetailsWidget`: Main workspace.
  - `CalibrationDialog`: Workflow wizard.
  - Worker Threads (`QThread`) for non-blocking operations.

### 2. Service Layer
- **Responsibility:** Orchestration of workflows, transaction boundaries.
- **Location:** `od_matrix_app/services/`
- **Key Components:**
  - `CalibrationService`: Coordinates Gravity Model & Assignment.
  - `AssignmentService`: Handles network loading and result comparison.
  - `UpdateService`: Manages Maximum Entropy iterations.
  - `ZoneService`, `ProjectService`: CRUD operations.

### 3. Computational Core (Engine)
- **Responsibility:** Pure mathematical algorithms (No DB dependencies).
- **Location:** `od_matrix_app/computational_engine/`
- **Key Components:**
  - `GravityModel`: Vectorized NumPy implementation.
  - `TrafficAssignment`: All-or-Nothing assignment (NetworkX/NumPy).
  - `MaximumEntropy`: Constrained optimization logic.

### 4. Persistence Layer (Data Access)
- **Technology:** SQLAlchemy + SQLite
- **Responsibility:** Data storage, retrieval, integrity.
- **Location:** `od_matrix_app/repositories/`
- **Pattern:** Repository Pattern + Unit of Work.
  - `UnitOfWork`: Manages atomic transactions.
  - `ProjectRepository`: Enforces composite aggregates (Projects own Zones).

## Data Flow Diagram

```mermaid
graph TD
    UI[Qt UI Integration] -->|Calls| Svc[Service Layer]
    Svc -->|Transaction| UoW[Unit of Work / Repositories]
    Svc -->|Data| Engine[Computational Core]
    UoW -->|SQL| DB[(SQLite Database)]
```

## Design Decisions

1.  **Unit of Work Context Manager:**
    We use `with UnitOfWork() as uow:` to ensure every service method has a defined transaction scope. This prevents partial data writes.

2.  **NumPy for Calculation:**
    All heavy lifting (Gravity Model, Matrix Updating) converts DB objects to NumPy arrays `(N, N)` for performance.

3.  **Signals/Slots for Async:**
    Long-running tasks (Calibration) run in background threads (`CalibrationWorker`), communicating progress back to UI via Qt Signals to keep the interface responsive.
