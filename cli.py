#!/usr/bin/env python3
"""Top-level CLI shim: python3 cli.py inventory|report|check|demo"""
import sys
from model_deprecation_migration_kit.cli import main
if __name__ == "__main__":
    sys.exit(main())
