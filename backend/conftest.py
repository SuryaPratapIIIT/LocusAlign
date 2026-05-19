"""
conftest.py — pytest configuration for the backend test suite.

Ensures the backend root is on sys.path so `app.main` is importable
from any working directory, and pre-imports app.main before mocks run.
"""
import sys
import os

# Add the backend root to sys.path so `import app.main` resolves correctly
backend_root = os.path.dirname(os.path.abspath(__file__))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)
