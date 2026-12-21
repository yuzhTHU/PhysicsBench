"""Use Datahugger for file inventories only. Keep transfers under the task budget."""
import ipaddress
import re
import json
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener


def check_public(url):
    parts = urlsplit(url)
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None
            or parts.port not in {None, 80, 443}):
        raise ValueError("Invalid public dataset URL")
    for result in socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM):
        address = ipaddress.ip_address(result[4][0])
        if not address.is_global or address.is_multicast:
            raise ValueError("Non-public dataset address")


class PublicRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_public(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def public_open(request, **kwargs):
    check_public(request.full_url)
    return build_opener(PublicRedirects).open(request, **kwargs)


def repository(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    if host in {"doi.org", "dx.doi.org"}:
        return True
    if Path(parts.path).suffix.lower() in {".csv", ".dat", ".json", ".zip", ".gz", ".fits", ".h5", ".xlsx"}:
        return False
    if "/files/" in parts.path or "/download/" in parts.path:
        return False
    return (host in {"zenodo.org", "datadryad.org", "www.datadryad.org", "osf.io",
                     "doi.pangaea.de", "data.mendeley.com", "figshare.com"}
            or host.endswith(".figshare.com") or parts.path.endswith("dataset.xhtml"))


def resolve(url):
    proc = subprocess.run([sys.executable, str(Path(__file__)), url],
                          capture_output=True, text=True, timeout=45)
    if proc.returncode:
        raise ValueError(proc.stderr.strip().splitlines()[-1][:400] if proc.stderr.strip()
                         else "Datahugger failed")
    files = json.loads(proc.stdout)
    if not files:
        raise ValueError("No repository files found")
    return files


def listing(url):
    import datahugger

    if match := re.fullmatch(r"https://doi\.org/10\.5281/zenodo\.(\d+)", url):
        url = "https://zenodo.org/records/" + match[1]
    if match := re.fullmatch(r"https://doi\.org/10\.6084/m9\.figshare\.(\d+)(?:\.v(\d+))?", url):
        url = "https://figshare.com/articles/dataset/_/" + match[1]
        if match[2]:
            url += "/" + match[2]
    files = datahugger.info(url, progress=False, unzip=False).files
    return [{k: item.get(k) for k in ("name", "link", "size", "hash", "hash_type")}
            for item in files]


if __name__ == "__main__":
    from contextlib import redirect_stdout

    with redirect_stdout(sys.stderr):
        import requests

        # Check each outgoing request including DOI and HTTP redirect targets.
        send = requests.Session.send

        def guarded_send(self, request, **kwargs):
            check_public(request.url)
            return send(self, request, **kwargs)

        requests.Session.send = guarded_send
        output = listing(sys.argv[1])
    print(json.dumps(output))
