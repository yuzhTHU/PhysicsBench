"""Private per-paper acquisition state, independent of solver-visible assets."""
import hashlib
import subprocess
import sys
from http.client import HTTPException
from pathlib import Path

from ...core.public_materials import PUBLIC_ASSET_TYPES
from ...store import read_json, sha, write_json
from . import resolver
from .discovery import discover, pdf_xml
from .reading import classify, INPUTS

ERRORS = (HTTPException, OSError, ValueError, subprocess.SubprocessError)


def verify(path, spec):
    size = spec.get("size")
    if str(size).isdecimal() and path.stat().st_size != int(size):
        raise ValueError("Repository file size mismatch")
    algorithm = str(spec.get("hash_type")).lower().replace("-", "")
    if spec.get("hash") and algorithm in {"md5", "sha1", "sha256", "sha512"}:
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, algorithm).hexdigest() != str(spec["hash"]).lower():
                raise ValueError("Repository checksum mismatch")


def acquire(sources, remaining, supplied=(), publisher=(), *, retry=False, api=None, reserved=0):
    from ..sources import AttachmentTooLarge, _github_code_url, transfer

    manifest = sources / "datasets.json"
    if retry:
        state = read_json(manifest)
    elif api is not None:
        rows, analysis = classify(pdf_xml(sources / "reference.pdf"), supplied, publisher, api)
        state = {"paper_sha256": sha(sources / "reference.pdf"), "discovery_error": None,
                 "datasets": rows, "analysis": analysis}
    else:
        rows, warning = discover(sources / "reference.pdf", supplied, publisher)
        state = {"paper_sha256": sha(sources / "reference.pdf"), "discovery_error": warning,
                 "datasets": rows}
    if retry and state["paper_sha256"] != sha(sources / "reference.pdf"):
        raise ValueError("Cannot retry with a different reference PDF")
    if retry and state["discovery_error"]:
        rows, state["discovery_error"] = discover(sources / "reference.pdf", (), ())
        by_url = {row["url"]: row for row in state["datasets"]}
        for row in rows:
            if row["url"] in by_url:
                existing = by_url[row["url"]]["evidence"]
                existing.extend(e for e in row["evidence"] if e not in existing)
            else:
                state["datasets"].append(row)
    state["private_budget_bytes"] = remaining
    remaining -= reserved
    # Reserve existing files before retrying an earlier failed entry.
    if retry:
        for row in state["datasets"]:
            for item in row.get("files", []):
                if item.get("status") == "included":
                    remaining -= item["bytes"]
    if remaining < 0:
        raise ValueError("Private budget is smaller than the retained files")
    attachments = []
    for index, row in enumerate(state["datasets"], 1):
        url = row["url"]
        # Keep derived results and ambiguous archives out of the public asset selector.
        private = "role" in row and row["role"] not in INPUTS
        folder = sources / ("private_data" if private else "data")
        row["id"] = f"D{index:03d}"
        row.pop("detail", None)
        files = row.setdefault("files", [])
        if not files:
            try:
                if resolver.repository(url):
                    row["method"] = "datahugger"
                    specs = resolver.resolve(url)
                elif github := _github_code_url(url):
                    row["method"] = "github"
                    specs = [{"link": github}]
                else:
                    row["method"] = "direct"
                    specs = [{"link": url}]
                if not isinstance(specs, list) or not specs or any(not isinstance(spec, dict) for spec in specs):
                    raise ValueError("Invalid repository file inventory")
                files.extend({"spec": spec} for spec in specs)
            except ERRORS as error:
                row.update(status="unavailable", detail=str(error))
                attachments.append(dict(group="data", url=url, status=row["status"], detail=str(error)))
                print(f"Dataset {index} unavailable: {error}", file=sys.stderr)
                continue
        for number, item in enumerate(files, 1):
            spec = item["spec"]
            stem = f"{index:02d}" if row["method"] == "direct" else f"{index:02d}-{number:04d}"
            path = folder / (stem + ".part")
            if path.is_symlink() or folder.is_symlink():
                raise ValueError("Unexpected symlink in dataset workspace")
            if item.get("status") == "included":
                previous = sources / item["file"]
                if previous.parent != folder or previous.stem != stem or previous.is_symlink():
                    raise ValueError("Unexpected dataset path")
                if previous.is_file() and previous.stat().st_size == item["bytes"] and sha(previous) == item["sha256"]:
                    attachments.append(item.copy())
                    continue
                remaining += item["bytes"]
                previous.unlink(missing_ok=True)
            item.clear()
            item.update(group="data", url=url, dataset_id=row["id"], spec=spec,
                        role=row.get("role", "unclassified"), private_only=private)
            try:
                if not isinstance(spec.get("link"), str) or not spec["link"]:
                    raise ValueError("Missing repository file URL")
                names = [str(spec.get("name") or "")]
                if Path(names[0]).suffix and Path(names[0]).suffix.lower() not in PUBLIC_ASSET_TYPES:
                    raise ValueError("Unsupported repository file format")
                if remaining <= 0 or (str(spec.get("size")).isdecimal() and int(spec["size"]) > remaining):
                    raise AttachmentTooLarge(f"Only {remaining} bytes available")
                folder.mkdir(exist_ok=True)
                trusted = "role" not in row and not retry and row["method"] == "direct" and any(
                    e["origin"] in {"metadata", "publisher"} for e in row["evidence"])
                if not transfer(spec["link"], path, pdf=False, limit=remaining, filenames=names,
                                opener=None if trusted else resolver.public_open):
                    raise ValueError("Expected a nonempty data file, received HTML or empty response")
                suffix = next((Path(n).suffix.lower() for n in names
                               if Path(n).suffix.lower() in PUBLIC_ASSET_TYPES), None)
                if not suffix:
                    raise ValueError("Unsupported attachment format")
                verify(path, spec)
                digest = sha(path)
                size = path.stat().st_size
                dest = path.with_suffix(suffix)
                path.replace(dest)
                item.update(status="included", file=str(dest.relative_to(sources)), bytes=size, sha256=digest)
                remaining -= size
            except ERRORS as error:
                path.unlink(missing_ok=True)
                item.update(status="over_budget" if isinstance(error, AttachmentTooLarge) else "unavailable",
                            detail=str(error))
                print(f"Dataset {index} file {number} unavailable: {error}", file=sys.stderr)
            attachments.append(item.copy())
        statuses = {f["status"] for f in files}
        row["status"] = (next(iter(statuses)) if len(statuses) == 1 else
                         "partial" if "included" in statuses else "unavailable")
    write_json(manifest, state)
    return attachments, remaining
