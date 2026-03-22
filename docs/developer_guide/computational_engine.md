# Computational Engine

The `computational_engine` package isolates pure mathematical logic from application state. This ensures that algorithms are testable, reusable, and free of database side-effects.

## 1. Gravity Model
**File:** `gravity_model.py`

### Algorithm
We implement a **Doubly-Constrained** gravity model using the balancing factor method (Furness/Fratar iterative balancing).

**Mathematical Formulation:**
$$ T_{ij} = O_i D_j A_i B_j f(C_{ij}) $$

Where balancing factors $A_i$ and $B_j$ are solved iteratively:
1. Initialize $B_j = 1$
2. Solve $A_i = \left[ \sum_j B_j D_j f(C_{ij}) \right]^{-1}$
3. Solve $B_j = \left[ \sum_i A_i O_i f(C_{ij}) \right]^{-1}$
4. Repeat to convergence.

### Implementation Details
- **Vectorization:** We use NumPy broadcasting to perform these sums over the entire matrix $(N \times N)$ simultaneously, achieving sub-10ms performance for typical networks.
- **Damping:** No explicit damping factor is currently used as the iterative balancing is stable for convex problems.

## 2. Maximum Entropy Matrix Updating
**File:** `update_service.py` (Coordinate) & Logic inline

### Algorithm
We use a gradient-based approach to minimize the objective function subject to traffic count constraints.

**Objective Function (Entropy Maximization):**
$$ Z(T) = \sum_{ij} \left( T_{ij} \ln \frac{T_{ij}}{t_{ij}} - T_{ij} + t_{ij} \right) $$

**Constraints:**
$$ \sum_{ij} T_{ij} P_{ij}^a = V_a \quad \forall a \in \text{observed links} $$

Where $V_a$ is observed volume.

### Implementation Setup
Currently, we implement a Gradient Descent approximation in `UpdateService`:
1. Calculate gradient based on link volume difference $(V_a - v_a)$.
2. Adjust OD pairs that use link $a$.
3. Re-run assignment.

*(Note: Future versions may switch to Multi-Proportional Fitting for faster convergence).*

## 3. Traffic Assignment
**File:** `network_assignment.py`

### Algorithm
**All-or-Nothing (AON):**
- Finds shortest path for every OD pair (Dijkstra/Floyd-Warshall).
- Assigns 100% of trips to that path.
- Suitable for uncongested networks (Andalalin context).

### Network Representation
The network is built as a `networkx.DiGraph`.
- **Node attributes:** ID, Centroid flag.
- **Link attributes:** Weight (Cost/Time).
