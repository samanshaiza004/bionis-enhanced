#!/usr/bin/env python3
"""Compatibility wrapper for `python tools/bionis.py generate`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bionis  # noqa: E402

raise SystemExit(bionis.main(["generate", *sys.argv[1:]]))
