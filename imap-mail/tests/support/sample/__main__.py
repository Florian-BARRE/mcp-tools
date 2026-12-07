# ====== Code Summary ======
# `python -m support.sample`: the smoke image's entry point (SmokeMain).

# ====== Standard Library Imports ======
import sys

# ====== Local Project Imports ======
from .smoke_main import SmokeMain

sys.exit(SmokeMain().run())
