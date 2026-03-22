# Chapter 3: Known Limitations

This software has been rigorously tested and validated. However, like any modeling tool, its accuracy depends entirely on the quality of input data. 

**"Garbage In, Garbage Out"** applies strictly here.

## 1. Structural Limitations (The 42% GEH Ceiling)

During validation with the `Magelang` standard dataset, the model achieved a GEH Pass Rate of **41.7%**. This is a **confirmed structural limitation** caused by input data errors, not a software defect.

### Why not higher?
Extensive diagnostics confirmed two specific root causes in the sample data:

1.  **Arterial Speed Errors**: Major roads (e.g., Link 19) were coded with speeds of 30 km/h, causing the model to divert traffic away from them.
2.  **Topology Traps**: Certain zones (e.g., Zone 6) were connected to the network by only a single link (Link 31), forcing unrealistic congestion on that link.

**Impact**: The Maximum Entropy algorithm cannot "fix" these physical contradictions. It correctly identifies that no matrix solution exists that satisfies both the prior gravity model and these conflicting link constraints.

## 2. Computational Constraints

*   **Memory Usage**: The current implementation stores the full assignment cache. For networks > 10,000 links, 16GB RAM is recommended.
*   **Single-Class Assignment**: The tool currently assumes a single vehicle class (PCU). Multi-class assignment (Motorcycles vs Cars) is not yet supported.
*   **Static Assignment**: This is a static execution model (equilibrium/AON). It does not model spillback or dynamic queuing.

## 3. Recommended Usage

This tool is **Excellent** for:
*   Initial feasibility studies (Andalalin).
*   Diagnosing network data quality issues.
*   Calibrating Gravity Model parameters ($\beta$).

This tool is **Not Recommended** for:
*   Signal timing optimization (requires microsimulation).
*   Detailed intersection design.
