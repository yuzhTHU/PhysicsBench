"""Metadata for a single research result in the intake pipeline."""
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Self


TASK_TYPES = {
    "理论物理": "主要通过理论推导得到物理结论",
    "计算物理": "主要通过仿真模拟得到物理结论",
    "实验物理": "主要通过分析实验数据得到物理结论",
}
DOMAINS = {
    "D1": "凝聚态与量子材料", "D2": "AMO 与量子信息", "D3": "粒子与核物理",
    "D4": "天体与宇宙学", "D5": "等离子体与聚变", "D6": "统计与非平衡物理",
    "D7": "流体与湍流", "D8": "光学与超快物理", "D9": "软物质与生物物理",
}


def _labels(field: str, values: object, choices: dict[str, str], other: str) -> tuple[str, ...]:
    allowed = (*choices, other)
    if not isinstance(values, (list, tuple)) or any(label not in allowed for label in values):
        raise ValueError(f"{field} must be an array of labels from {allowed}")
    labels = tuple(label for label in allowed if label in values)
    if other in labels and len(labels) > 1:
        raise ValueError(f"{other} must be the only label in {field}")
    return labels


@dataclass(frozen=True, kw_only=True)
class ResearchMetadata:
    id: str
    source: str
    title: str
    published_on: date | None = None
    solved_on: date | None = None
    summary: str = ""
    authors: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    task_types: tuple[str, ...] = ()
    physics_domains: tuple[str, ...] = ()
    url: str | None = None
    journal_reference: str | None = None
    doi: str | None = None
    pdf_url: str | None = None
    pdf_path: Path | None = None
    source_path: Path | None = None
    supplementary_urls: tuple[str, ...] = ()
    data_urls: tuple[str, ...] = ()
    code_urls: tuple[str, ...] = ()
    version: int | None = None
    sha256: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "task_types", _labels("task_types", self.task_types, TASK_TYPES, "其他"))
        object.__setattr__(self, "physics_domains", _labels("physics_domains", self.physics_domains, DOMAINS, "Others"))

    def to_dict(self) -> dict:
        record = asdict(self)
        record["task_types"] = list(self.task_types)
        record["physics_domains"] = list(self.physics_domains)
        for key in ("published_on", "solved_on"):
            if record[key] is not None:
                record[key] = record[key].isoformat()
        for key in ("pdf_path", "source_path"):
            if record[key] is not None:
                record[key] = str(record[key])
        return record

    @classmethod
    def from_dict(cls, record: dict) -> Self:
        values = dict(record)
        # Records from the original intake schema had one optional label per axis.
        legacy_types = {"theoretical": "理论物理", "computational": "计算物理", "experimental": "实验物理"}
        old_type = values.pop("research_type", None)
        old_domain = values.pop("domain", None)
        if old_type in legacy_types:
            values.setdefault("task_types", (legacy_types[old_type],))
        if old_domain in DOMAINS:
            values.setdefault("physics_domains", (old_domain,))
        for key in ("published_on", "solved_on"):
            if values.get(key) is not None:
                values[key] = date.fromisoformat(values[key])
        for key in ("pdf_path", "source_path"):
            if values.get(key) is not None:
                values[key] = Path(values[key])
        for key in ("authors", "keywords", "supplementary_urls", "data_urls", "code_urls"):
            if key in values:
                if not isinstance(values[key], (tuple, list)) or not all(isinstance(v, str) for v in values[key]):
                    raise ValueError(f"{key} must be an array of strings")
                values[key] = tuple(values[key])
        return cls(**values)
