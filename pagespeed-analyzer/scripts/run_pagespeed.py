#!/usr/bin/env python3
"""Compatibility entry point for the bundled analyzer; accepts all its flags."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pagespeed_analyzer import entrypoint

if __name__ == "__main__":
    raise SystemExit(entrypoint())
