# OD Matrix Estimator

Open-source OD Matrix Estimator for Indonesian Andalalin (Traffic Impact Analysis) — Python/PyQt6/SQLite desktop application.

## Description
OD Matrix Estimator is a comprehensive desktop application developed using Python, PyQt6, and SQLite, designed specifically for traffic impact analysis (Andalalin) in Indonesia. 

It implements several robust algorithms for trip distribution and assignment:
- **Prior Matrix Generation**: Gravity Model (Doubly Constrained)
- **Matrix Updating**: Maximum Entropy (MaxEnt) methodology
- **Traffic Assignment**: All-or-Nothing (AoN) and User Equilibrium (UE) using the Frank-Wolfe algorithm.

The application allows users to forecast future travel demand, analyze network capacity, and automatically generate compliance-ready Indonesian Andalalin PDF reports.

## Features
- **Project & Zone Management**: Define traffic zones, trip productions, and attractions based on Indonesian land use rates.
- **Network Management**: Import and edit nodes and links, calculating capacity and free-flow speed using PKJI 2023 standards.
- **Matrix Calibration & Updating**: Calibrate gravity models and update matrices using traffic counts via Maximum Entropy.
- **Forecasting & Assignment**: Forecast future matrices using doubly-constrained growth factors and assign trips to the network.
- **Export & Reporting**: Export OD matrices, desire lines, and link performance to Excel. Generate ready-to-use Andalalin PDF reports.

## Installation

### Prerequisites
- Python 3.9 or higher
- Git

### Setup
1. Clone the repository:
   ```bash
   git clone https://github.com/[username]/od-matrix-estimator.git
   cd od-matrix-estimator
   ```

2. (Optional but recommended) Create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Initialize the database schema:
   ```bash
   alembic upgrade head
   ```

## Usage
1. Launch the application:
   ```bash
   python run_app.py
   ```
2. Start by creating a new **Project** from the initial screen.
3. Import your **Zones**, **Nodes**, and **Links** via the provided Excel templates (see `Magelang_Test_Dataset.xlsx` for reference).
4. Run the Gravity Calibration or perform a Maximum Entropy update using observed traffic counts.
5. Use the **Traffic Assignment** tab to run All-or-Nothing or User Equilibrium to validate against your network.
6. Export the final matrix and generate the Andalalin Report.

## Example Dataset
A sample dataset `Magelang_Test_Dataset.xlsx` is provided in the root directory. You can use this to explore the application's capabilities, including ground truth matrices for sensitivity analysis.

## License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
