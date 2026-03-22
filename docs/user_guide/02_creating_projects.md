# Creating Projects

The **Project** is the fundamental container for all your work in the OD Matrix Correction App. It organizes zones, traffic counts, networks, and analysis results (calibration, assignment, ME updates).

## Overview of Project Structure

When you create a project, the system initializes a dedicated workspace in the database. Each project contains its own:
- **Zones:** Production/Attraction data.
- **Network:** Nodes and Links (or Cost Matrix).
- **Traffic Counts:** Observed volumes for calibration.
- **OD Matrices:** A history of Prior, Calibrated, and Updated matrices.

## Step-by-Step: Creating a New Project

1. **Open the New Project Dialog:**
   - Click the **(+) New Project** button in the toolbar.
   - Or navigate to **File > New Project**.
   - Or use the keyboard shortcut `Ctrl+N`.

   ![New Project Dialog](../images/01_new_project.png)

2. **Fill in Project Details:**
   - **Project Name:** Choose a descriptive name (e.g., "Surabaya West Corridor 2024").
   - **Location:** City or region name.
   - **Analysis Year:** The baseline year for the data (e.g., 2024).
   - **Project Type:**
     - **Andalalin:** For Traffic Impact Analysis studies.
     - **Planning:** For long-term master planning.
     - **Research:** For academic or experimental models.

3. **Confirm:**
   - Click **Create**.
   - The project will appear in your project list. Double-click it or click **Open** to enter the project dashboard.

## Managing Zones

Once inside a project, your first task is usually defining zones (Traffic Analysis Zones - TAZ).

### Adding Zones Manually

1. Go to the **Zone Management** tab or click **Project > Manage Zones**.
2. Click **Add Zone**.
3. Enter the required data:
   - **Zone ID:** Unique integer identifier options.
   - **Name:** Descriptive label (e.g., "CBD", "Industrial Park").
   - **Production:** Total trip productions (from Trip Generation model).
   - **Attraction:** Total trip attractions.
   - **Centroid (X, Y):** Coordinates for distance calculations.

### Importing Zones from CSV

For larger projects, manually entering zones is tedious. You can import them in bulk:

1. Prepare a CSV file using this template:
   ```csv
   zone_id,name,production,attraction,x,y
   1,Zone A,1000,1200,10.5,5.2
   2,Zone B,800,600,12.1,8.4
   ...
   ```
2. Click **Import > Zones from CSV**.
3. Select your file. The system will validate the data and import valid rows.

## Importing Network Data

The application supports two modes of network representation:

### 1. Simple Cost Matrix (for Gravity Model only)
If you don't have a full network graph, you can just provide a Zone-to-Zone cost matrix (Travel Time or Distance).

1. Go to **Import > Cost Matrix**.
2. Upload a CSV matrix (first row and first column should be Zone IDs).

### 2. Full Network (Nodes & Links)
Required for Traffic Assignment and ME Updating.

1. **Import Nodes:** `node_id, x, y, is_centroid`
2. **Import Links:** `link_id, source_node, target_node, length, capacity, speed`

*(Note: Currently, full network import is handled via the Database API or by manually adding links in the database setup phase. UI for bulk network import is coming in v1.1)*

## Next Steps

Now that your project is set up with zones and a network, you are ready to:

- [Run Gravity Model Calibration](03_calibration_workflow.md)
- [Validate with Traffic Assignment](04_interpreting_results.md)
