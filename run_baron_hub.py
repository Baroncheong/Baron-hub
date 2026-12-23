"""Entry point for PyInstaller (it needs a plain script, not a package)."""
import sys

from baron_hub.app import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
