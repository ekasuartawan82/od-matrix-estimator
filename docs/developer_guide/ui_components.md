# UI Components

The User Interface is built with PyQt6. This section outlines the visual hierarchy.

## Main Application Window
**Class:** `MainWindow` (`od_matrix_app/ui/main_window.py`)

- **Role:** Root container.
- **Layout:** `QMainWindow` with:
  - `QMenuBar`: File/Edit/Help menus.
  - `QToolBar`: Quick actions (New, Open).
  - `QStatusBar`: Context messages.
  - `QStackedWidget`: Central widget for navigating views (Project List vs Project Details).

## Core Widgets

### 1. Project List
**Class:** `ProjectListWidget`
- Displays summary table of all projects.
- Context menu for Open/Delete.

### 2. Project Details
**Class:** `ProjectDetailsWidget`
- The "Dashboard" for a single project.
- **Tabs:**
  1. **Overview:** Stats summary.
  2. **Zones:** `ZoneManagementWidget`.
  3. **Network:** `NetworkSummaryWidget`.
  4. **Calibration:** `CalibrationWidget`.
  5. **Assignment:** `AssignmentResultsWidget`.
  6. **Matrix Update:** `MatrixUpdateDialog`.

## Dialogs

### Calibration Dialog
**Class:** `CalibrationDialog`
- Modal wizard.
- **Inputs:** `CalibrationParametersWidget` (Spinboxes).
- **Process:** Spawns `CalibrationWorker` thread.
- **Outputs:** `CalibrationResultsWidget` (Matplotlib canvas).

## Threading Model

To prevent UI freezing during heavy calculations (Gravity Model on dense matrices), we use `QThread`.

**Pattern:**
1. UI initiates action (e.g., "Run Calibration").
2. `CalibrationWorker` is instantiated with parameters.
3. Worker signals connected to UI slots:
   - `progress_update(int, str)` -> Updates Progress Bar.
   - `finished(Result)` -> Updates Results View.
   - `error(str)` -> Shows Alert.
4. `worker.start()`.
