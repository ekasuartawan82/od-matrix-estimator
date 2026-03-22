# Getting Started with OD Matrix Correction App

## What This Application Does

The OD Matrix Correction Application helps transportation planners calibrate Origin-Destination (OD) matrices using traffic count data. This is essential for:

- Andalalin (Traffic Impact Analysis) studies in Indonesia
- Transportation demand modeling
- Infrastructure planning validation

**Key Features:**
- Gravity model calibration with multiple impedance functions
- Maximum Entropy matrix updating to match observed counts
- All-or-Nothing traffic assignment
- Comprehensive validation metrics (GEH, RMSE, R²)

## System Requirements

**Minimum:**
- Python 3.9 or higher
- 4GB RAM
- 500MB disk space

**Recommended:**
- Python 3.11
- 8GB RAM
- SSD storage

## Installation

### Step 1: Install Python Dependencies

```bash
pip install -r requirements.txt
```

### Step 2: Initialize Database

```bash
python -m od_matrix_app.database.init_db
```

### Step 3: Verify Installation

```bash
python -m od_matrix_app.main --version
```

Expected output: `OD Matrix App v1.0.0`

## Your First Project

Let's create a simple project to understand the workflow.

### Launch the Application

```bash
python -m od_matrix_app.main
```

You should see the main window:

![Main Window Screenshot](../images/01_main_window.png)

### Create a New Project

1. Click **File → New Project** (or press `Ctrl+N`)
2. Fill in project details:
   - **Name**: "My First Project"
   - **Location**: "Kota Magelang"
   - **Analysis Year**: 2024
   - **Project Type**: "Andalalin"

![New Project Dialog](../images/01_new_project.png)

3. Click **Create**

### Add Zones

For this tutorial, we'll add 3 simple zones:

1. Click **Project → Manage Zones** (or press `Ctrl+M`)
2. Click **Add Zone** button
3. Enter zone details:

**Zone 1:**
- Zone ID: 1
- Name: "Residential Area"
- Production: 1000 trips/hour
- Attraction: 800 trips/hour

**Zone 2:**
- Zone ID: 2
- Name: "Commercial District"
- Production: 800 trips/hour
- Attraction: 1200 trips/hour

**Zone 3:**
- Zone ID: 3
- Name: "Industrial Zone"
- Production: 700 trips/hour
- Attraction: 500 trips/hour

![Zone Management](../images/01_zones.png)

### Import Distance Matrix

For real projects, you'd calculate distances from network analysis. For this tutorial:

1. Create a CSV file `distances.csv`:

```csv
,1,2,3
1,0,5,10
2,5,0,8
3,10,8,0
```

2. Click **File → Import → Cost Matrix**
3. Select `distances.csv`

### Next Steps

Now that you have a project with zones, you can:

- Run calibration (see [Calibration Workflow](03_calibration_workflow.md))
- Perform traffic assignment
- Update matrices with traffic counts

## Common First-Time Issues

### Issue: "Database not initialized"

**Solution:** Run `python -m od_matrix_app.database.init_db`

### Issue: "Import error: No module named 'PyQt6'"

**Solution:** Install dependencies: `pip install -r requirements.txt`

### Issue: "Application crashes on startup"

**Possible causes:**
1. Python version < 3.9
2. Corrupted database file
3. Missing Qt platform plugin

**Solution:** Check Python version, delete `od_matrix.db`, reinstall dependencies.

## Where to Go From Here

- **[Creating Projects](02_creating_projects.md)** - Detailed project setup guide
- **[Calibration Workflow](03_calibration_workflow.md)** - Running calibration
- **[Troubleshooting](05_troubleshooting.md)** - Common problems and solutions
