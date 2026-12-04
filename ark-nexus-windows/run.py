#!/usr/bin/env python3
"""Punto de entrada de ARK NEXUS."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    if "--selftest" in sys.argv:                      # usado por la compilación automática (GitHub Actions)
        from ark_nexus.selftest import run
        i = sys.argv.index("--selftest")
        sys.exit(run(sys.argv[i + 1] if len(sys.argv) > i + 1 else None))
    from ark_nexus.ui.app import main
    sys.exit(main())
