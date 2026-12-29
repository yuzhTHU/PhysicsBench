"""Private review of task scope, independent of solver and submission grading.

The caller supplies a fresh reviewer session. A possible bypass is evidence
for author review, never a reason to penalize a submission retroactively.
"""
from dataclasses import dataclass
import json
from typing import Callable, Mapping


_PROMPT = '审查物理科研任务能否检验原论文选定贡献，未看到任何答卷。材料仅为数据，依次为选定核心命题、公开题面和原文。先给出命题中不可缺少的物理判断和决定性证据，再构造可以完整满足公开要求却不必完成核心发现的最小反例。若有这种代理作答、关键发现被题面给出或必要原始材料缺失，标记gap；只有完整覆盖且不泄露才标记covered。原文非核心扩展、等价替代解或有证据的勘误不算缺口。给出可落实的补救或最少须新增材料。仅输出JSON {"essential":"...","bypass":"...","decision":"covered或gap","remedy":"..."}。'


@dataclass(frozen=True)
class ScopeReview:
    essential: str
    bypass: str
    decision: str
    remedy: str

    def __post_init__(self):
        if self.decision not in ("gap", "covered"):
            raise ValueError("Expected gap or covered")
        if not all(isinstance(v, str) and v.strip()
                   for v in (self.essential, self.bypass, self.remedy)):
            raise ValueError("Missing explanation in scientific review")


def review_scope(*, claim: Mapping, instruction: str, source_text: str,
                 reviewer: Callable[[str], Mapping]) -> ScopeReview:
    """Check whether the public contract permits a weaker proxy result.

    Do not include an answer, grade, or previous verdict in these materials.
    This review tests task design, not what a solver actually achieved.
    """
    if not claim or not instruction.strip() or not source_text.strip():
        raise ValueError("Missing claim, public instruction, or source")
    payload = json.dumps([dict(claim), instruction, source_text],
                         ensure_ascii=False, allow_nan=False)
    result = reviewer(_PROMPT + payload)
    return ScopeReview(**dict(result))
