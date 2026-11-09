"""python -m bridge LOCAL_CONFIG PUBLIC_CONFIG"""

from __future__ import annotations

import sys

from bridge.main import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
