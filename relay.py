"""Compatibility entry point for callers of the 1.0 controller."""
from pivot import *  # Preserve the original Python adapter API as well as the CLI.


if __name__ == "__main__":
    cli()
