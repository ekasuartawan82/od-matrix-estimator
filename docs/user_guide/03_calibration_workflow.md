# Calibration Workflow

Calibration is the process of estimating the parameters of the Gravity Model so that the synthesized trip distribution matches observed travel behavior.

## Concept: The Gravity Model
The app uses a Doubly-Constrained Gravity Model. The core flow equation is:

$$ T_{ij} = A_i B_j O_i D_j f(C_{ij}) $$

Where:
- $T_{ij}$: Trips from zone $i$ to $j$
- $O_i, D_j$: Total productions and attractions
- $C_{ij}$: Cost (distance or time)
- $f(C_{ij})$: Impedance function (decay curve)

## Running Calibration

### 1. Open Project Details
Double-click your project to open the dashboard. Navigate to the **Calibration** tab.

### 2. Configure Parameters
You will see the **Calibration Configuration** panel:

- **Impedance Function:**
  - **Exponential ($e^{-\beta C_{ij}}$):** Best for short-distance inner-city trips.
  - **Power ($C_{ij}^{-\alpha}$):** Better for inter-city or regional models.

- **Cost Measure:** 
  - **Time (minutes):** If free-flow speeds are available.
  - **Distance (km):** If only geometry is available.

- **Parameter Range:** define the search space for the optimization.
  - **Min / Max:** e.g., 0.01 to 0.20 for exponential.
  - **Step Size:** e.g., 0.01. Smaller steps = more precision but slower.

### 3. Execute
Click **Run Calibration**. 

The system will:
1. Iteratively test each parameter value in the range.
2. For each value, run the Gravity Model and Traffic Assignment.
3. Compare the resulting flows against observed Traffic Counts.
4. Calculate RMSE (Root Mean Square Error) for each test.

### 4. Interpretation of Results
Once complete, the **Calibration Results** panel will display:

- **Optimal Parameter:** The value of $\beta$ or $\alpha$ that minimized RMSE.
- **R-Squared ($R^2$):** Goodness of fit (closer to 1.0 is better).
- **Convergence Plot:** A graph showing RMSE vs Parameter value. Look for a clear "U" shape indicating a global minimum was found.

**Decision Guide:**
- If the curve is flat: Your cost matrix might not explain travel behavior well.
- If the minimum is at the edge (min or max): Extend your search range.

### 5. Save Results
Click **Save Results** to store the calibrated OD Matrix. This matrix becomes the "Prior Matrix" for the next step (ME Updating).
