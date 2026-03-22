# Interpreting Validation Results

After calibration or assignment, it is crucial to validate how well the model replicates reality. The app provides several industry-standard metrics.

## Key Metrics

### 1. GEH Statistic
The GEH statistic is an empirical formula used in traffic engineering to compare two sets of traffic volumes.

$$ GEH = \sqrt{\frac{2(M - C)^2}{M + C}} $$

Where $M$ is the modeled hourly volume and $C$ is the observed count.

**Interpretation:**
- **GEH < 5.0:** Good fit. The error is small relative to the volume.
- **GEH 5.0 - 10.0:** Moderate error. Implementation may be acceptable but warrants investigation.
- **GEH > 10.0:** Poor fit. Significant discrepancy.

**Standards (UK DMRB / US FHWA):**
- > 85% of links should have GEH < 5.0 for a calibrated model.

### 2. RMSE (Root Mean Square Error)
A measure of the average magnitude of the error.

- **Lower is Better:** Ideally close to 0.
- **%RMSE:** RMSE divided by average volume. < 30% is generally acceptable.

### 3. R-Squared ($R^2$)
Measures the correlation between modeled and observed flows.
- **Target:** > 0.85 for a robust model.

## Maximum Entropy (ME) Matrix Updating

If the Gravity Model calibration alone does not meet GEH targets (e.g., pass rate < 85%), you can use **Matrix Updating**.

### How It Works
The ME algorithm (based on Willumsen's method) subtly adjusts the cells of your "Prior" OD Matrix (from calibration) to better match the observed traffic counts, while minimizing distortion of the trip distribution pattern.

### Steps
1. Select the calibrated OD matrix.
2. Go to **Update Matrix** tab.
3. specific constraints (Tolerance = 0.001 usually).
4. Run Update.

### Validation
The app will show "Before" and "After" metrics.
- You should see GEH Pass Rate increase (often to 95-100%).
- Ideally, the $R^2$ of the OD Matrix vs Prior OD Matrix should remain high (> 0.95), indicating you haven't destroyed the underlying gravity model logic.

## Quality Tiers

The app assigns a quality tier to your model results:

| Tier | GEH Pass Rate | Description | Represents |
|------|---------------|-------------|------------|
| **A** | > 85% | Excellent | High confidence for design |
| **B** | 70-85% | Good | Suitable for planning |
| **C** | 50-70% | Fair | Check inputs/network |
| **D** | < 50% | Poor | Calibration failed |

**Action Plan:**
- **Tier C/D:** Do not proceed to Andalalin application. Re-check your Zone generation (P/A) or Network links (Speeds/Capacities).
- **Tier B:** Acceptable for master plans, but try ME updating.
- **Tier A:** Ready for reporting.
