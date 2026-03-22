
# Configuration additions
import os
import sys
sys.path.insert(0, os.path.abspath('../..'))

project = 'OD Matrix Estimation System'
copyright = '2025, Eka Suartawan'
author = 'Eka Suartawan'
release = '1.0.0'

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',  # Google/NumPy docstring support
    'sphinx.ext.viewcode',
    'sphinx.ext.intersphinx',
]

html_theme = 'sphinx_rtd_theme'
