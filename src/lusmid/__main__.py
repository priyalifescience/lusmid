"""`python -m lusmid ...` runs the same command line as the `lusmid` script."""
import sys

from .cli import main

sys.exit(main())
