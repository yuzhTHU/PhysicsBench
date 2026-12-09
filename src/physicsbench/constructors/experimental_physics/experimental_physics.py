"""Construct tasks that reproduce a result from experimental measurements."""
from pathlib import Path

from ..base_constructor import BaseConstructor

ASSETS = Path(__file__).resolve().parent


class ExperimentalPhysicsConstructor(BaseConstructor):
    prompt_path = ASSETS / "prompt.md"
    demo_task = ASSETS / "demo_task"
