# Contributing Guide

We welcome contributions to the OD Matrix Correction App!

## Development Environment Setup

### 1. Prerequisities
- Python 3.9+
- Git

### 2. Clone and Install
```bash
git clone https://github.com/yourusername/od_matrix_app.git
cd od_matrix_app
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
pip install -r requirements-dev.txt # Install testing tools
```

### 3. Initialize Database
```bash
python -m od_matrix_app.database.init_db
```

## Running Tests
We use `pytest` for all testing.

```bash
# Run all tests
pytest

# Run specific suite
pytest tests/integration/
pytest tests/unit/
```

### Test Structure
- `tests/unit/`: Fast tests for individual classes (GravityModel, Graph).
- `tests/integration/`: End-to-end workflows (Database + Service + Engine).

## Pull Request Process

1. **Fork the repo** and create your branch (`git checkout -b feature/amazing-feature`).
2. **Commit your details** (`git commit -m 'Add amazing feature'`).
3. **Run Tests** ensuring all pass.
4. **Push to branch** (`git push origin feature/amazing-feature`).
5. **Open a Pull Request**.

## Coding Standards
- **Style:** We follow PEP 8.
- **Formatting:** Use `black` for auto-formatting.
- **Type Hinting:** All service methods must include type hints.

```python
# Good
def calculate_cost(distance: float, speed: float) -> float:
    return distance / speed

# Bad
def calculate_cost(d, s):
    return d / s
```
