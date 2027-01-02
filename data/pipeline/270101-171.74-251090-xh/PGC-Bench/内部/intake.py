#!/usr/bin/env python3
"""PGC-Bench · 将中文 Markdown 作者目录打包、导出合规示例或单独提交认领。离线运行。"""
import csv
import html
import json
import re
import shutil
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pgc
from pgc import need

PLAIN = {"研究委托.md": "public/question.md", "可用条件.md": "public/inputs.md",
         "复核记录.md": "private/reference.md"}
INFO = ("署名", "认领领域", "题号", "主领域", "类型")
SOURCE = {"论文标题": "title", "论文链接": "url", "论文版本": "version", "来源与授权": "basis"}
META = (*SOURCE, "输入充分性", "研究范围", "原文核对", "泄题词")
CLAIM = {"核心发现": "finding", "原文位置": "locator", "覆盖范围": "breadth",
         "论证深度": "depth", "关键检验": "test", "等价路线": "alternative",
         "易误判答案": "near_miss", "竞争解释": "rival", "输入依据": "available"}
RESERVED = {"question.md", "inputs.md", "instructions.md", "card.json", "report.md", "reference.md",
            "registration.json", "form.json", "manifest.json", "draft.json", "private-notes.json",
            "认领.md", "发现卡.md", *PLAIN}
LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")
COMMENT = re.compile(r"<!--.*?-->", re.S)
BULLET = re.compile(r"^(?:[-*+]|\d+[.)、])\s+")
PLACEHOLDER = re.compile(
    r"(?im)^\s*(?:#{1,6}\s*|[-*+]\s+)?[\[【<（(＊*]*\s*"
    r"(?:待填|待补|请填写|请填入|请替换|占位|TODO\b|TBD\b|\.{3,}\s*$|…+\s*$|_{3,}\s*$)"
    r"|[【\[<]\s*(?:待填|待补|请填写|占位|TODO\b|TBD\b)")


def regular(path):
    need(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1 and
         path.stat().st_size > 0, "缺文件、文件为空或为链接 " + path.name)


def text(path):
    regular(path)
    try:
        s = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as e:
        raise pgc.Error(path.name + " 需要 UTF-8 纯文本") from e
    need("\0" not in s, "不是纯文本 " + path.name)
    return s


def filled(value, label):
    plain = COMMENT.sub("", value).strip()
    need(plain and pgc.norm(plain) and not PLACEHOLDER.search(plain),
         label + " 为空或仍有占位内容")
    return value.strip()


def registration(path, full=False):
    fields = {}
    for i, line in enumerate(COMMENT.sub("", text(path)).splitlines(), 1):
        line = BULLET.sub("", line.strip())
        if not line or re.match(r"^#\s+", line):
            continue
        line = re.sub(r"^\*\*([^*]+)\*\*", r"\1", line)
        row = re.fullmatch(r"([^:：]+)[:：](.*)", line)
        need(row, f"认领.md 第 {i} 行请用“字段名：内容”")
        key, value = (v.strip() for v in row.groups())
        need(key in INFO, "认领.md 未知字段 " + key)
        need(key not in fields, "认领.md 字段重复 " + key)
        fields[key] = value
    for name in INFO if full else INFO[:2]:
        filled(fields.get(name, ""), "认领.md 的" + name)
    domains = list(dict.fromkeys(d.upper() for d in re.split(r"[\s,，、]+", fields["认领领域"]) if d))
    row = dict(person=fields["署名"], domains=domains)
    pgc.registration(row)
    if full:
        row["id"] = pgc.code(fields["题号"])
        need(fields["主领域"].upper() in domains, "主领域必须是已认领的一个领域")
        need(fields["类型"] in ("理论", "实验", "计算"), "类型请填写理论、实验或计算")
    return row, fields


def claim(path, output):
    row, _ = registration(path)
    pgc.write(output, row)
    return row


def sections(s):
    """Keep paragraph and equation boundaries. Only Markdown headings delimit fields."""
    level = 0
    heading = ""
    body = []
    fence = None
    for line in s.splitlines():
        mark = re.match(r"^\s*([~]{3,}|[\x60]{3,})", line)
        if mark:
            token = mark.group(1)
            if fence is None:
                fence = token
            elif token.startswith(fence) and not line[mark.end():].strip():
                fence = None
        head = None if fence else re.match(r"^\s*(#{1,6})\s+(.+?)\s*$", line)
        if head:
            yield level, heading, "\n".join(body).strip()
            level, heading = len(head.group(1)), head.group(2).strip().rstrip("：:").strip()
            body = []
        else:
            body.append(line)
    need(fence is None, "发现卡.md 有未闭合的代码块")
    yield level, heading, "\n".join(body).strip()


def card_from_markdown(path, row, fields):
    meta, claims = {}, []
    active = None
    title_seen = False
    for level, name, value in sections(COMMENT.sub("", text(path))):
        context = "发现卡.md 的 " + name
        if level == 0:
            need(not value, "发现卡.md 请从标题开始")
        elif level == 1:
            need(not (title_seen or meta or claims or value), "发现卡.md 仅允许一个开头总标题")
            title_seen = True
        elif level == 2 and name in META:
            need(name not in meta, context + " 重复")
            meta[name] = filled(value, context)
            active = None
        elif level == 2 and (match := re.fullmatch(r"发现\s*(\d+)", name)):
            n = len(claims) + 1
            need(int(match[1]) == n, f"发现必须从 1 连续编号，此处应为发现 {n}")
            need(not value, context + " 下要用三级标题填写各项依据")
            active = {"id": "C" + str(n)}
            claims.append(active)
        elif level == 3 and name in CLAIM:
            need(active is not None, context + " 应放在“## 发现 数字”下面")
            key = CLAIM[name]
            need(key not in active, active["id"] + " 的" + name + "重复")
            active[key] = filled(value, active["id"] + " 的" + name)
        else:
            raise pgc.Error("发现卡.md 未知标题或层级有误 " + "#" * level + " " + name)
    for name in META:
        need(name in meta, "发现卡.md 缺少 " + name)
    need(claims, "发现卡.md 缺少 ## 发现 1")
    for c in claims:
        for label, key in CLAIM.items():
            need(key in c, c["id"] + " 缺少 " + label)
    leaks = [filled(BULLET.sub("", line.strip()), "泄题词")
             for line in meta["泄题词"].splitlines() if line.strip()]
    need(len(set(map(pgc.norm, leaks))) >= 2, "请分行提供至少两个不同的泄题词")
    source = {key: meta[label] for label, key in SOURCE.items()}
    url = source["url"]
    link = re.fullmatch(r"\[[^\]]*\]\((https://.+)\)|<(https://.+)>", url)
    if link:
        source["url"] = url = link[1] or link[2]
    parsed = urlsplit(url)
    need(parsed.scheme == "https" and parsed.hostname and parsed.username is None and not re.search(r"\s", url),
         "论文链接请只填写一个 HTTPS 地址")
    return dict(id=row["id"], domain=fields["主领域"].upper(), kind=fields["类型"],
                scope=meta["研究范围"], coverage=meta["原文核对"], source=source, sufficiency=meta["输入充分性"], leaks=leaks, claims=claims)


def data_files(root, inputs):
    base = root / "数据"
    need(not base.is_symlink(), "数据目录不能为链接")
    if not base.exists():
        return []
    need(base.is_dir() and not any(f.is_dir() for f in base.iterdir()), "数据/ 下仅放平铺附件")
    listed = set(LINK.findall(inputs))
    files = []
    for name in pgc.tree(base):
        p = base / name
        need(name.casefold() not in RESERVED and p.suffix.lower() in pgc.FORMATS,
             "附件与保留文件重名或格式不支持 " + name)
        need(name in listed, f"请在可用条件.md 用 [说明]({name}) 直接链接附件，不加 数据/ 前缀")
        files.append(p)
    return files


def screen_public(case, author_files):
    """Supplement the coordinator checks with private-copy and encoded-marker checks."""
    card = pgc.read(case / "private/card.json")
    secrets = [card["source"]["title"], *card["leaks"], *(c["finding"] for c in card["claims"])]
    paper = re.search(r"arxiv\.org/(?:abs|html|pdf)/(\d{4}\.\d{4,5})", card["source"]["url"], re.I)
    secrets.extend(v for v in author_files if len(pgc.norm(v)) >= 10)
    markers = [pgc.norm(v) for v in secrets]
    if paper:
        secrets.append(paper[1])
    for path in (case / "public").iterdir():
        if path.suffix.lower() not in pgc.TEXT:
            raw = path.read_bytes().lower()
            need(not any(s.encode().lower() in raw for s in secrets if len(s) >= 3),
                 "二进制附件含私有标记 " + path.name)
            continue
        s = text(path)
        if path.suffix.lower() == ".json":
            s += "\n" + json.dumps(pgc.parse(s), ensure_ascii=False)
        decoded = unicodedata.normalize("NFKC", html.unescape(unquote(s)))
        folded = pgc.norm(decoded)
        need(not any(m in folded for m in markers) and not (paper and paper[1] in decoded),
             "公开材料含题源或私有内容 " + path.name)
        need(not re.search(r"(?im)^\s*(?:[-*]\s*)?(?:署名|认领领域|出题人|作者)\s*[:：]|"
                           r"^\s*#{2,3}\s*(?:泄题词|核心发现|易误判答案)\s*$|"
                           r"https?://|file://|/Users/|10\.\d{4,9}/|[\w.+-]+@[\w.-]+\.[a-z]{2,}", decoded),
             "公开材料疑含身份、题源或私有栏目 " + path.name)


def pack(folder, output):
    need(folder.is_dir() and not folder.is_symlink(), "需要真实的作者文件夹")
    need(not output.exists() and not output.is_symlink(), "输出已存在，请使用新文件名")
    need(not output.resolve().is_relative_to((folder / "数据").resolve()), "输出不能放在数据目录")
    row, fields = registration(folder / "认领.md", full=True)
    card = card_from_markdown(folder / "发现卡.md", row, fields)
    originals, docs = {}, {}
    for name in PLAIN:
        regular(folder / name)
        originals[name] = (folder / name).read_bytes()
        try:
            s = originals[name].decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise pgc.Error(name + " 需要 UTF-8 纯文本") from error
        need("\0" not in s, "不是纯文本 " + name)
        filled(s, name)
        need(re.sub(r"^#+\s*", "", COMMENT.sub("", s).strip()) != Path(name).stem, "请填写正文 " + name)
        docs[name] = s
    assets = data_files(folder, docs["可用条件.md"])
    need(len(assets) + 5 <= 4096 and sum(p.stat().st_size for p in assets) < 300 * 1024**2,
         "附件超过收件限制，请改为目录交接")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "author.zip"
        dest = Path(tmp) / "received"
        key = row["id"] + "/"
        with zipfile.ZipFile(stage, "x", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("registration.json", pgc.encode(row))
            z.writestr(key + "private/card.json", pgc.encode(card))
            for name, rel in PLAIN.items():
                z.writestr(key + rel, originals[name])
            for path in assets:
                regular(path)
                with path.open("rb") as src, z.open(key + "public/" + path.name, "w") as dst:
                    shutil.copyfileobj(src, dst)
        # Use the actual receiving protocol. Invalid packages never appear at the output path.
        result = pgc.receive(stage, dest)
        screen_public(dest / row["id"], [text(folder / "认领.md"), text(folder / "发现卡.md"),
                                         docs["复核记录.md"]])
        with stage.open("rb") as src, output.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    return dict(result, file=str(output), sha256=pgc.digest(output))


def render_card(card):
    parts = ["# 发现卡"]
    for label, key in SOURCE.items():
        parts.append("## " + label + "\n\n" + card["source"][key])
    parts.append("## 输入充分性\n\n" + card["sufficiency"])
    parts.extend(["## 研究范围\n\n"+card["scope"],"## 原文核对\n\n"+card["coverage"]])
    parts.append("## 泄题词\n\n" + "\n".join("- " + word for word in card["leaks"]))
    for i, c in enumerate(card["claims"], 1):
        parts.append(f"## 发现 {i}")
        for label, key in CLAIM.items():
            parts.append("### " + label + "\n\n" + c[key])
    return "\n\n".join(parts) + "\n"


def export(case, output, author):
    info = pgc.check(case)
    card = info["card"]
    pgc.registration(dict(person=author, domains=[card["domain"]]))
    need(not output.exists() and not output.is_symlink(), "输出目录已存在，请另选新目录")
    need(not output.resolve().is_relative_to(case.resolve()), "输出目录不能放在原案例中")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        dest = Path(tmp) / "markdown"
        dest.mkdir()
        fields = (author.strip(), card["domain"], card["id"], card["domain"], card["kind"])
        lines = ["# 认领"] + [k + "：" + v for k, v in zip(INFO, fields)]
        (dest / "认领.md").write_text("\n\n".join(lines) + "\n", encoding="utf-8")
        (dest / "发现卡.md").write_text(render_card(card), encoding="utf-8")
        for name, rel in PLAIN.items():
            shutil.copyfile(case / rel, dest / name)
        links = set(LINK.findall(text(dest / "可用条件.md")))
        added = []
        for rel in info["files"]:
            if not rel.startswith("public/") or rel in PLAIN.values():
                continue
            name = rel[len("public/"):]
            need("/" not in name, "示例附件需要先平铺并更新链接 " + name)
            (dest / "数据").mkdir(exist_ok=True)
            shutil.copyfile(case / rel, dest / "数据" / name)
            if name not in links:
                added.append(f"- [{name}]({name})")
        if added:
            with (dest / "可用条件.md").open("a", encoding="utf-8") as f:
                f.write("\n\n## 附件\n\n" + "\n".join(added) + "\n")
        # Reparse and verify the actual ZIP before publishing the editable example.
        result = pack(dest, Path(tmp) / "verify.zip")
        with zipfile.ZipFile(result["file"]) as z:
            restored = pgc.parse(z.read(card["id"] + "/private/card.json"))
            need(restored == card, "原发现卡含无法无损转写的字段，请先核对格式")
        dest.rename(output)
    return dict(id=card["id"], folder=str(output), added_links=len(added),
                excluded_private=[s for s in info["files"] if s.startswith("private/")
                                  and s not in ("private/reference.md", "private/card.json")],
                warnings=result["warnings"])


