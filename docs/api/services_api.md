# OD Matrix Correction App - API Documentation

## Services API

High-level services for managing projects, calibration, assignment, and matrix updates.

### ProjectService
`od_matrix_app.services.project_service.ProjectService`

*   **create_project(name: str, location: str, analysis_year: int, project_type: str = 'General') -> ProjectSummary**
    Creates a new project with the given metadata.
    *   `name`: Unique project name.
    *   `location`: Location description.
    *   `analysis_year`: Year of analysis (e.g., 2024).
    *   `project_type`: Type of project (e.g., 'Andalalin').
    *   *Returns*: `ProjectSummary` object containing ID and details.

*   **get_project(project_id: int) -> Project**
    Retrieves project details by ID.

*   **list_projects() -> List[ProjectSummary]**
    Lists all available projects.

### ZoneService
`od_matrix_app.services.zone_service.ZoneService`

*   **add_zone(project_id, zone_id, name, production, attraction, centroid_x, centroid_y)**
    Adds a zone to a project.
    *   `project_id`: ID of the project.
    *   `zone_id`: User-defined integer ID for the zone.
    *   `name`: Name of the zone (e.g. "Kec. Magelang Utara").
    *   `production`: Trips produced (originating).
    *   `attraction`: Trips attracted (destined).
    *   `centroid_x`, `centroid_y`: Coordinates for centroid.

*   **get_zones(project_id) -> List[Zone]**
    Returns all zones for a project.

### CalibrationService
`od_matrix_app.services.calibration_service.CalibrationService`

*   **run_calibration(project_id, impedance_function, parameter_min, parameter_max, parameter_step) -> CalibrationResult**
    Calibrates the Gravity Model parameter ($beta$) against traffic counts.
    *   `impedance_function`: 'exponential', 'power', or 'tanner'.
    *   `parameter_min`, `parameter_max`, `parameter_step`: Range of parameters to test (Grid Search).
    *   *Returns*: `CalibrationResult` with optimal parameter and curve.

*   **save_calibration_result(result: CalibrationResult) -> int**
    Saves the result to the history and creates the Calibrated OD Matrix.
    *   *Returns*: ID of the created OD Matrix.

### AssignmentService
`od_matrix_app.services.assignment_service.AssignmentService`

*   **run_assignment(project_id: int, od_matrix_id: int) -> AssignmentResult**
    Runs traffic assignment (All-or-Nothing) using the specified OD Matrix.
    *   *Returns*: `AssignmentResult` containing link volumes and comparison with observed counts.

### UpdateService
`od_matrix_app.services.update_service.UpdateService`

*   **run_update(project_id, prior_matrix_id, parameters) -> UpdateResult**
    Updates an OD Matrix using Maximum Entropy Estimation (ME) to match traffic counts.
    *   `parameters`: Dict containing `max_iterations` (int), `target_rmse` (float), `learning_rate` (float), `tolerance` (float).
    *   *Returns*: `UpdateResult` containing the updated matrix and convergence history.

*   **save_updated_matrix(project_id, result: UpdateResult, name: str) -> int**
    Saves the updated matrix to the database.
