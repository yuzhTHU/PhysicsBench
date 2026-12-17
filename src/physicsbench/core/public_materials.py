"""Check solver-facing file references against the directory actually shipped."""
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

INPUT_LIMIT = 100_000_000
PUBLIC_ASSET_TYPES = {".csv", ".tsv", ".txt", ".dat", ".json", ".zip", ".gz", ".fits", ".fit", ".xlsx",
                      ".h5", ".hdf5", ".npy", ".npz", ".tif", ".tiff", ".png", ".jpg", ".jpeg", ".parquet",
                      ".mp4"}
PRIVATE = re.compile(r"(?<![A-Za-z0-9_.-])(?:sources?|solutions?|grading|src)[/\\]", re.I)
EXTERNAL = re.compile(r"(?:https?|ftp|file)://|(?:^|\s)www\.", re.I)
PAPER_ID = re.compile(r"\barxiv\s*:\s*(?:\d{4}\.\d{4,5}|[a-z.-]+/\d{7})|\bdoi\s*:\s*10\.\d{4,9}/", re.I)
HOST_PATH = re.compile(r"(?<![A-Za-z0-9_])(?:/(?:home|tmp|mnt|data2|usr|opt)/|[A-Za-z]:[/\\])")
LOOKUP = re.compile(
    r"(?:参见|详见|查阅|参阅|参照|参考|阅读|见|查找|检索|访问)\s*(?:相关|所附|这篇|该)?"
    r"(?:原论文|原文|论文|互联网|网上|网络资料|外部资料)"
    r"|(?:从|去)\s*(?:网上|互联网|外部网站)(?:查|检索|下载|获取)"
    r"|\b(?:see|consult|look up|refer to|download from)\s+(?:the\s+)?"
    r"(?:(?:(?:original|source) )?(?:paper|article)|internet|online (?:resources|documentation))\b"
    r"|\b(?:equation|eq\.|figure|fig\.|table|appendix|section)\s+[\w.()–-]+\s+(?:of|in)\s+the\s+(?:paper|article)\b",
    re.I)
LINKS = re.compile(
    r"""!?\[[^\]\n]*\]\(\s*(?:<([^>\n]+)>|([^\s)]+))"""
    r"""|^\s*\[[^\]\n]+\]:\s*(?:<([^>\n]+)>|(\S+))"""
    r"""|(?:href|src)\s*=\s*["']([^"']+)["']""", re.M | re.I)
BARE_INPUT = re.compile(
    r"""(?<![A-Za-z0-9_.-])((?:[A-Za-z0-9_.-]*/)+[A-Za-z0-9_.-]+\."""
    r"""(?:csv|tsv|npy|npz|h5|hdf5|fits|pdf|png|svg|md|txt|json|yaml|toml|py|lean)(?:\.gz)?)\b""", re.I)
NAMED_INPUT = re.compile(
    r"""(?:读取|读入|载入|参见|见文件|使用文件|\b(?:read|load|open|consult)\s+(?:the\s+)?(?:file\s+)?)"""
    r"""\s*[‘“"'`]?([\w./-]+\.(?:csv|tsv|npy|npz|h5|hdf5|fits|pdf|png|svg|md|txt|json|yaml|toml|py|lean)(?:\.gz)?)""", re.I)
MATH = re.compile(
    r"(?<!\\)(?:\$\$(?:\\.|(?!\$\$)[\s\S])+\$\$|(?<!\$)\$(?!\$)(?:\\.|[^$\n\\])+\$(?!\$)"
    r"|\\\((?:\\(?!\)).|[^\\\n])+\\\)|\\\[(?:\\(?!\]).|[^\\]|\n)+\\\])"
)


def check_input_size(files) -> None:
    if sum(p.stat().st_size for p in files) > INPUT_LIMIT:
        raise ValueError("Public inputs exceed 100 MB. Preserve all scientifically essential inputs.")


def check_public_materials(problem: Path) -> None:
    root = problem.resolve()
    files = [p for p in root.rglob("*") if p.is_file()]
    check_input_size(files)
    for path in files:
        if path.suffix.lower() not in {".md", ".txt", ".rst", ".html", ".htm", ".json", ".yaml", ".yml",
                                       ".py", ".lean", ".toml", ".csv", ".tsv", ".ipynb"}:
            continue
        text = path.read_text(encoding="utf-8")
        for pattern in (PRIVATE, EXTERNAL, PAPER_ID, HOST_PATH, LOOKUP):
            if match := pattern.search(text):
                raise ValueError(f"{path.relative_to(root)} refers outside the solver materials: {match.group()}")
        # Markdown's link syntax overlaps with bracketed factors followed by parentheses.
        math = [m.span() for m in MATH.finditer(text)]
        targets = [next(group for group in m.groups() if group is not None) for m in LINKS.finditer(text)
                   if m.group(5) is not None or not any(start <= m.start() < end for start, end in math)]
        for m in BARE_INPUT.finditer(text):
            name = m.group(1)
            before = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
            if (name.startswith(("submission/", "output/", "results/")) and ".." not in Path(name).parts
                    and re.search(r"提交|输出|写入|保存|\b(?:submit|write|save|output)\b", before, re.I)):
                continue
            targets.append(name)
        targets.extend(NAMED_INPUT.findall(text))
        for target in targets:
            url = urlsplit(target)
            ref = unquote(url.path)
            if url.scheme or url.netloc or Path(ref).is_absolute() or "\\" in ref:
                raise ValueError(f"{path.relative_to(root)} has an external reference: {target}")
            if ref:
                dest = (path.parent / ref).resolve()
                if not dest.is_relative_to(root) or not dest.exists():
                    raise ValueError(f"{path.relative_to(root)} has an unavailable input: {target}")
