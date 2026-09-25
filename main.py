#!/usr/bin/env python3
"""auth-tester entry point.

Authorized credential-testing tool. Use only against systems you own or have
explicit, written permission to test.
"""

from __future__ import annotations

import sys

from interface.cli import main

if __name__ == "__main__":
    sys.exit(main())
