"""Typed interchange format for a constructor's private research graph."""

from dataclasses import asdict, dataclass
from graphlib import CycleError, TopologicalSorter
from typing import ClassVar, Generic, Literal, Self, TypeVar, cast, get_args

Kind = TypeVar("Kind", bound=str)
TheoreticalNodeKind = Literal["required_prior", "contextual_prior", "research_judgment", "result"]
ComputationalNodeKind = Literal["required_prior", "contextual_prior", "numerical_judgment", "result"]
ExperimentalNodeKind = Literal["required_prior", "contextual_prior", "observation", "analysis_judgment", "result"]


def record(value: object, *fields: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"Expected an object with exactly these fields: {', '.join(fields)}")
    missing = set(fields) - value.keys()
    extra = value.keys() - set(fields)
    if missing or extra:
        raise ValueError(f"Expected an object with exactly these fields: {', '.join(fields)}. "
                         f"Missing: {sorted(missing)}. Unexpected: {sorted(map(str, extra))}.")
    return value


def text(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ValueError("Expected nonempty text")
    return value.strip()


def array(value: object) -> list:
    if not isinstance(value, list):
        raise ValueError("Expected a JSON array")
    return value


@dataclass(frozen=True)
class ResearchNode(Generic[Kind]):
    id: str
    kind: Kind
    statement: str
    source_locator: str
    source_evidence: str
    depends_on: tuple[str, ...]


@dataclass(frozen=True)
class ResearchGraph(Generic[Kind]):
    """Constructor-specific kinds share the same JSON fields and graph semantics."""

    main_question: str
    main_result_id: str
    nodes: tuple[ResearchNode[Kind], ...]
    target_result_ids: tuple[str, ...] = ()

    node_kinds: ClassVar[tuple[str, ...]]
    result_kinds: ClassVar[tuple[str, ...]]

    def __post_init__(self) -> None:
        text(self.main_question)
        ids = {text(node.id) for node in self.nodes}
        if len(ids) != len(self.nodes) or self.main_result_id not in ids:
            raise ValueError("Node IDs must be unique and include main_result_id")
        edges = {}
        for node in self.nodes:
            text(node.statement)
            text(node.source_locator)
            text(node.source_evidence)
            parents = set(node.depends_on)
            if len(parents) != len(node.depends_on) or parents - ids:
                raise ValueError(f"{node.id} has duplicate or unknown dependencies")
            if node.kind not in self.node_kinds:
                raise ValueError(f"{node.id} has an invalid node kind: {node.kind}")
            if bool(parents) != (node.kind in self.result_kinds):
                raise ValueError(f"{node.id}: result nodes must have dependencies and other nodes must be roots")
            edges[node.id] = parents
        results = self.ids_of(*self.result_kinds)
        targets = self.target_result_ids or (self.main_result_id,)
        if len(set(targets)) != len(targets) or not set(targets) <= results or self.main_result_id not in targets:
            raise ValueError("Target result IDs must be unique results and include the main conclusion")
        sinks = ids - set().union(*edges.values())
        if sinks != {self.main_result_id} or self.main_result_id not in results:
            raise ValueError(f"The main conclusion ({self.main_result_id}) must be the unique sink and be a result node. "
                             f"Nodes without consumers: {', '.join(sorted(sinks)) or '(none)'}")
        try:
            TopologicalSorter(edges).prepare()
        except CycleError as error:
            raise ValueError("Research dependencies must be acyclic") from error

    def ids_of(self, *kinds: str) -> set[str]:
        return {node.id for node in self.nodes if node.kind in kinds}

    @classmethod
    def from_dict(cls, value: object) -> Self:
        if isinstance(value, dict) and "target_result_ids" in value:
            data = record(value, "main_question", "main_result_id", "nodes", "target_result_ids")
            targets = tuple(map(text, array(data["target_result_ids"])))
            if not targets:
                raise ValueError("Expected at least one target result ID")
        else:
            data = record(value, "main_question", "main_result_id", "nodes")
            targets = ()
        nodes = []
        for item in array(data["nodes"]):
            node = record(item, "id", "kind", "statement", "source_locator", "source_evidence", "depends_on")
            nodes.append(ResearchNode(
                text(node["id"]), cast(Kind, text(node["kind"])), text(node["statement"]),
                text(node["source_locator"]), text(node["source_evidence"]), tuple(map(text, array(node["depends_on"]))),
            ))
        return cls(text(data["main_question"]), text(data["main_result_id"]), tuple(nodes), targets)

    def to_dict(self) -> dict:
        result = {"main_question": self.main_question, "main_result_id": self.main_result_id,
                  "nodes": [{**asdict(node), "depends_on": list(node.depends_on)} for node in self.nodes]}
        if self.target_result_ids:
            result["target_result_ids"] = list(self.target_result_ids)
        return result

    @property
    def targets(self) -> set[str]:
        return set(self.target_result_ids or (self.main_result_id,))


@dataclass(frozen=True)
class TheoreticalResearchGraph(ResearchGraph[TheoreticalNodeKind]):
    node_kinds = get_args(TheoreticalNodeKind)
    result_kinds = ("result",)


@dataclass(frozen=True)
class ComputationalResearchGraph(ResearchGraph[ComputationalNodeKind]):
    node_kinds = get_args(ComputationalNodeKind)
    result_kinds = ("result",)


@dataclass(frozen=True)
class ExperimentalResearchGraph(ResearchGraph[ExperimentalNodeKind]):
    node_kinds = get_args(ExperimentalNodeKind)
    result_kinds = ("result",)
