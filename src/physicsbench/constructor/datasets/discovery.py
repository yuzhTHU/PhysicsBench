"""Find data citations in Poppler's page text and link annotations."""
import re
import subprocess
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from ...collector.utils import web_url

ADDRESS = re.compile(r"""(?i)https?://[^\s<>"']+|\b10\.\d{4,9}/[-\w./:()]+""")
DATA = re.compile(r"\b(?:data(?:sets?)?|measurements?|observations?|accession|catalogue?)\b", re.I)
ACCESS = re.compile(r"available|access|deposit|download|archiv|obtain|retriev|hosted|provided|stored|released", re.I)
ACCESSION = re.compile(r"\baccession(?: (?:id|number|code))?[: #]+([A-Z0-9][A-Z0-9_.-]*\d)\b", re.I)
SECTION = re.compile(r"^(?:data availability(?: statement)?|availability of data)\b", re.I)
END = re.compile(r"^(?:code availability|references|acknowledg[e]?ments|author contributions|bibliography)\b", re.I)


def normalize(value):
    if not value or value.startswith("#"):
        return None
    if value.startswith("10."):
        value = "https://doi.org/" + value
    try:
        web_url(value)
        parts = urlsplit(value)
        if parts.hostname in {"doi.org", "dx.doi.org"}:
            return "https://doi.org" + parts.path.lower()
        return value
    except ValueError:
        return None


def parse_xml(xml):
    # Poppler can emit unescaped ampersands in font names and link attributes.
    return ET.fromstring(re.sub(rb"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)", b"&amp;", xml))


def extract(xml):
    for page in parse_xml(xml).iter("page"):
        in_section = False
        start = 0
        lines = list(page.iter("text"))
        texts = ["".join(line.itertext()).strip() for line in lines]
        for i, (line, text) in enumerate(zip(lines, texts)):
            if SECTION.match(text):
                in_section = True
            if END.match(text):
                in_section = False
                start = i + 1
                continue
            labels = {a.get("href", ""): "".join(a.itertext()) for a in line.iter("a")}
            links = list(labels)
            for match in ADDRESS.finditer(text):
                value = match.group().rstrip(".,;:]")
                if value.count(")") > value.count("("):
                    value = value.rstrip(")")
                if not any(url.startswith(value) or value in url for url in links):
                    links.append(value)
            if not links:
                continue
            context = " ".join(texts[max(start, i-2):i+1])
            if not in_section and not (DATA.search(context) and ACCESS.search(context)):
                continue
            if re.match(r"^(?:\[?\d+\]?[. ]+\w+[, ])", text, re.I):
                continue
            for link in dict.fromkeys(links):
                url = normalize(link)
                if url:
                    yield url, {"page": int(page.get("number")), "text": context,
                                "original": link, "label": labels.get(link),
                                "accession_ids": ACCESSION.findall(context)}


def pdf_xml(pdf):
    return subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", "-hidden", str(pdf)],
                          capture_output=True, timeout=45, check=True).stdout


def discover(pdf, supplied, publisher):
    records = {}

    def add(url, evidence):
        key = normalize(url) or url
        row = records.setdefault(key, {"url": key, "evidence": []})
        if evidence not in row["evidence"]:
            row["evidence"].append(evidence)

    for label, urls in (("metadata", supplied), ("publisher", publisher)):
        for url in urls:
            add(url, {"origin": label, "original": url})
    warning = None
    try:
        for url, evidence in extract(pdf_xml(pdf)):
            add(url, {"origin": "pdf", **evidence})
    except (OSError, subprocess.SubprocessError, ET.ParseError, ValueError) as error:
        warning = str(error)
    return list(records.values()), warning
