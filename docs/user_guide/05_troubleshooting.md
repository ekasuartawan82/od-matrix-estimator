# Troubleshooting Guide

Common issues and how to resolve them.

## Installation & Startup

### Error: "No module named 'PyQt6'"
**Cause:** Dependencies are not installed.
**Fix:** Run `pip install -r requirements.txt`.

### Error: "Database not initialized"
**Cause:** The `od_matrix.db` file is missing or empty.
**Fix:** Run `python -m od_matrix_app.database.init_db`.

### Application Does Not Open
**Check:**
1. Are you running from the root directory?
2. Is your Python version 3.9+? (`python --version`)
3. Check `app.log` in the root directory for specific error tracebacks.

## Project Management

### "Cannot delete project: Constraint Failed"
**Cause:** The project has dependent data (Zones, Calibration Results) that failed to cascade delete.
**Fix:** This should be handled automatically in v1.0. If manual, delete the dependent results first via the "Delete Results" button in Project Details.

## Calibration & Analysis

### "Optimization failed: Gradient Exploded"
**Cause:** Your cost matrix values or $\beta$ parameter are too high, causing floating point overflow.
**Fix:**
- Reduce $\beta_{max}$ search range (try 0.1 instead of 1.0).
- Check standard units: Length in km (not meters), Time in minutes.

### "No matching traffic counts found"
**Cause:** Your network link IDs do not match the `link_id` in your Traffic Counts data.
**Fix:** Verify the Link IDs in `Manage Network` vs your Traffic Count import CSV.

### "GEH Pass Rate is 0%"
**Cause:** Mismatch in units (e.g., Daily traffic vs Hourly capacity).
**Fix:** Ensure Productions/Attractions are Hourly, and Traffic Counts are Hourly.

## Reporting Bugs

If you find a persistent issue:
1. Locate `app.log`.
2. Copy the last error block.
3. Submit issue to the development team with:
   - Steps to reproduce.
   - Screenshot of error dialog.
   - The log snippet.
