# Database Schema

The application uses SQLite with SQLAlchemy ORM.

## Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    PROJECT ||--o{ ZONE : contains
    PROJECT ||--o{ NETWORK_NODE : contains
    PROJECT ||--o{ NETWORK_LINK : contains
    PROJECT ||--o{ OD_MATRIX : contains
    PROJECT ||--o{ COST_Matrix : contains
    PROJECT ||--o{ CALIBRATION_RESULT : has
    
    NETWORK_LINK ||--o{ TRAFFIC_COUNT : has
    
    NETWORK_NODE }|--|| ZONE : correlates_to
```

## Tables

### 1. `projects`
- `id`: PK, Integer
- `name`: String
- `location`: String
- `analysis_year`: Integer
- `created_at`: DateTime

### 2. `zones`
- `id`: PK
- `project_id`: FK -> projects.id
- `zone_id`: Integer (User defined ID)
- `name`: String
- `production`: Float
- `attraction`: Float
- `centroid_x`: Float
- `centroid_y`: Float

### 3. `network_links`
- `id`: PK
- `project_id`: FK
- `source_node_id`: Integer
- `target_node_id`: Integer
- `length`: Float (km)
- `capacity`: Float (veh/hr)
- `free_flow_speed`: Float (km/h)

### 4. `traffic_counts`
- `id`: PK
- `project_id`: FK
- `link_id`: FK -> network_links.id
- `volume`: Float
- `hour`: Integer

## Storage Strategy

### OD Matrices
OD Matrices are stored efficiently.
- **Metadata:** Stored in `od_matrices` table (`matrix_type`, `method_used`).
- **Data payload:** Stored as JSON blob in `matrix_data` column (List of Lists).
- **Reasoning:** For sizes < 1000 zones, JSON text blob in SQLite is performant enough and simplifies schema vs normalized `od_pairs` table (which would have $N^2$ rows).

### Cost Matrices
Similar to OD Matrices, stored as JSON blobs for rapid loading into NumPy.
