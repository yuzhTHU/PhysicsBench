"""Run this task's calibrated judge with the installed PhysicsBench package."""
from pathlib import Path

from physicsbench.constructor.constructor_261224.grading import main

if __name__ == "__main__":
    main(Path(__file__).resolve().parents[1])
