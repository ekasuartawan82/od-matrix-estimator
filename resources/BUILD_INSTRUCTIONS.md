# Build Instructions for OD Matrix Estimator v1.0

This guide explains how to package the application into a standalone executable for Windows (.exe) and macOS (.app).

## Prerequisites

1.  **Python 3.10+** installed.
2.  **Git** (optional, to clone repo).

## 1. Setup Environment

Open your terminal (macOS/Linux) or Command Prompt/PowerShell (Windows) and navigate to the project directory.

```bash
# Install dependencies
pip install -r requirements.txt

# Install PyInstaller
pip install pyinstaller
```

## 2. Build the Application

We use a shared `od_matrix_app.spec` file for building.

### On macOS

```bash
pyinstaller od_matrix_app.spec --clean --noconfirm
```

*   **Output:** `dist/ODMatrixEstimator.app`
*   **Run:** Double-click the `.app` or drag to Applications.

### On Windows

```powershell
pyinstaller od_matrix_app.spec --clean --noconfirm
```

*   **Output:** `dist/ODMatrixEstimator/ODMatrixEstimator.exe` (or single file if configured, currently directory-based)
*   **Note:** The current spec creates a directory-based build (easier for debugging).
*   **Icon:** The spec file points to `od_matrix_app/resources/icon.png`. On Windows, PyInstaller might warn about .ico. If you want a proper .ico file:
    1.  Convert `icon.png` to `icon.ico` using an online converter.
    2.  Update `od_matrix_app.spec`: change `icon='od_matrix_app/resources/icon.png'` to `icon='od_matrix_app/resources/icon.ico'`.

## 3. Important Notes for Windows Users

*   **Database:** The application stores its database in your user folder: `C:\Users\<YourName>\.od_matrix_estimator\od_matrix.db`. This ensures it works even if installed in `Program Files`.
*   **Console Window:** The current spec sets `console=False`, so no black terminal window will appear. If the app crashes on startup, change `console=True` in `.spec` and rebuild to see errors.

## 4. Troubleshooting

*   **Missing Icons:** Ensure `od_matrix_app/resources/icon.png` exists.
*   **Import Errors:** If the app fails to start, run it from terminal to see errors. You might need to add hidden imports to `.spec`.
*   **Permission Denied:** Ensure you have write access to the `dist` folder.

---
**OD Matrix Estimator Team**
