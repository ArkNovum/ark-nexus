#!/usr/bin/env python3
"""Punto de entrada de ARK NEXUS."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ark_nexus.ui.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
