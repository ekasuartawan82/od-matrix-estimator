
OD Matrix Estimation System Documentation
==========================================

.. toctree::
   :maxdepth: 2
   :caption: Contents:

   introduction
   installation
   user_guide
   api_reference
   validation_results

Introduction
============

Professional OD matrix estimation system for Indonesian Andalalin studies.

Key Features:
- Gravity model with systematic calibration
- Furness balancing with numerical stability
- Network assignment (mesh topology support)
- Comprehensive validation (GEH, R², RMSE)

Installation
============

.. code-block:: bash

   git clone https://github.com/ekasuartawan/od-matrix-estimator
   cd od-matrix-estimator
   pip install -r requirements.txt
   python setup.py install

API Reference
=============

Computational Engine
--------------------

.. automodule:: od_matrix_app.computational_engine.gravity_model
   :members:
   :undoc-members:
   :show-inheritance:

.. automodule:: od_matrix_app.computational_engine.furness_balancing
   :members:

.. automodule:: od_matrix_app.computational_engine.network_assignment
   :members:

Services Layer
--------------

.. automodule:: od_matrix_app.services.calibration_service
   :members:

.. automodule:: od_matrix_app.services.project_service
   :members:

Validation Results
==================

Synthetic Mesh Network Validation (Day 32)
-------------------------------------------

Dataset: 7 zones, 24 links, 43 cycles
Noise: 11.6% CV (realized)

Results:
- R²: 0.9829
- GEH Pass: 100%
- β Recovery: 0.16 (true: 0.15)

See walkthrough_day_32.md for full analysis.
