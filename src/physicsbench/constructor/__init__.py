from ..core.task_path import TaskPath
from .base_constructor import BaseConstructor
from .computational_physics_constructor import ComputationalPhysicsConstructor
from .experimental_physics_constructor import ExperimentalPhysicsConstructor
from .research_graph import ComputationalResearchGraph, ExperimentalResearchGraph, TheoreticalResearchGraph
from .theoretical_physics_constructor import TheoreticalPhysicsConstructor

CONSTRUCTORS = {
    "theoretical_physics": TheoreticalPhysicsConstructor,
    "experimental_physics": ExperimentalPhysicsConstructor,
    "computational_physics": ComputationalPhysicsConstructor,
}

__all__ = ["BaseConstructor", "TaskPath", "TheoreticalPhysicsConstructor", "ExperimentalPhysicsConstructor",
           "ComputationalPhysicsConstructor", "TheoreticalResearchGraph", "ExperimentalResearchGraph",
           "ComputationalResearchGraph", "CONSTRUCTORS"]
