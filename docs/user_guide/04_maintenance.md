# Chapter 4: Maintenance & Data Quality

This chapter covers how to diagnose data issues and maintain the quality of your OD matrix estimation model.

## 1. Known Data Limitations (Magelang Dataset Example)

During the development and validation of this tool with the standard Magelang dataset, specific structural limitations were identified. These serve as excellent case studies for what to look for in your own data.

### Case A: Input Attribute Errors (Link 19)
**Symptom**: Massive under-prediction of traffic volume.
- **Observed**: 945 veh/hr
- **Modeled**: ~157 veh/hr
- **Error**: -6x difference

**Root Cause**: Incorrect Speed Attribute.
- The network definition listed Link 19 as **30 km/h**.
- In reality, an arterial road carrying 945 veh/hr typically operates at **50-60 km/h**.
- The model treated it as a "slow local road" and diverted traffic to faster alternatives.

**Fix**: Update the link attributes in your network definition (Excel/CSV) to reflect realistic free-flow speeds before importing.

### Case B: Topology Traps (Link 31 / Zone 6)
**Symptom**: Massive over-prediction of traffic volume.
- **Observed**: 228 veh/hr
- **Modeled**: ~824 veh/hr
- **Error**: +3.6x difference

**Root Cause**: Missing Network Links (Topology).
- The model network connected **Zone 6** (Production: 1000 trips) to the rest of the world via **only Link 31**.
- Therefore, the model *forced* nearly all Zone 6 traffic onto Link 31.
- Real-world traffic clearly has other exit routes that were not digitized in the simple network map.

**Fix**: Digitization required. You must add the missing connector links or local streets to the network graph so traffic can disperse naturally.

---

## 2. Diagnostic Protocol (How to Debug Your Model)

If your GEH Pass Rate is low (< 70%), follow this 4-step protocol before blaming the software:

### Step 1: Network Connectivity Check
Ensure all zones are reachable. Converting a one-way street wrong can isolate a whole neighborhood.
*Tool provided in: Analysis -> Diagnostics Menu*

### Step 2: Production/Attraction Balance
Check if your total generated trips ($P$) roughly match total observed counts ($V$) on the cordon/screenlines.
- Ratio $Total P / Total V$ should be consistent (e.g. 0.8 - 1.2).
- If Ratio < 0.5, your trip generation model is underestimating demand.

### Step 3: Link-Level GEH Analysis
Sort your link results by GEH score (descending). Look for patterns.
- Are all high-GEH links on the same corridor? (Corridor attribute error)
- Are they all around one zone? (Zone loading point error)

### Step 4: Cost Attribute Audit (The "Test 4" Method)
For the worst links, check the **Speed** and **Length** in the database.
- Does 20 km/h make sense for a major road?
- Does 1 km length make sense for a short bridge?
- **Garbage In, Garbage Out.** The model routes based on *Time*. If Speed is wrong, Time is wrong, and Routing is wrong.

## 3. Improving Model Performance

To move from "Good" (GEH 70%) to "Excellent" (GEH 85%+):

1.  **Iterative Speed Calibration**: Use "Speed-Flow Curves" (Volume Delay Functions) if you have capacity data.
2.  **Turn Penalties**: Add penalties for right turns at major intersections to prevent unrealistic "rat-running".
3.  **Centroid Connectors**: Ensure large zones have multiple connectors to spread the load, preventing the "Link 31" issue.
