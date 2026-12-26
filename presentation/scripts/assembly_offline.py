"""Publish one standalone HTML edition from the final OOBB assembly PDF."""
from base64 import b64encode
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import pymupdf


def viewer_template():
    scripts = Path(__file__).resolve().parent
    if scripts.name == "lib":
        scripts = scripts.parent
    return scripts.parent / "templates" / "assembly_page_viewer.html"


def web_url(value):
    url = urlsplit(value)
    if url.scheme not in ("https", "http") or not url.netloc:
        raise ValueError(f"Expected a web URL, received {value!r}")
    return value


def page_links(page):
    links = []
    for link in page.get_links():
        if link["kind"] != pymupdf.LINK_URI:
            raise ValueError(f"Unsupported PDF link on page {page.number + 1}: {link}")
        box = link["from"] * page.rotation_matrix
        width, height = page.rect.width, page.rect.height
        links.append({
            "url": web_url(link["uri"]),
            "rect": [box.x0 / width, box.y0 / height, box.width / width, box.height / height],
        })
    return links


def download(label, path, content):
    if not content or not label.strip():
        raise ValueError(f"Empty attachment or label: {path}")
    return {
        "label": label,
        "name": path.name,
        "base64": b64encode(content).decode("ascii"),
    }


def publish_offline_guide(**kwargs):
    """Use the book's manifest slides for labels and steps. Render the PDF in order."""
    kwargs.setdefault("dpi", 144)
    kwargs.setdefault("attachments", {})
    kwargs.setdefault("template", viewer_template())
    pdf = Path(kwargs["pdf"])
    target = Path(kwargs.get("output", pdf.with_suffix(".html")))
    if target.suffix.lower() != ".html" or pdf.suffix.lower() != ".pdf":
        raise ValueError("Expected a PDF input and an HTML output")
    content = pdf.read_bytes()
    downloads = []
    downloads.append(download("Save PDF", pdf, content))
    for label, filename in kwargs["attachments"].items():
        path = Path(filename)
        if path.resolve() == target.resolve() or any(d["name"] == path.name for d in downloads):
            raise ValueError(f"Duplicate or self-referential attachment: {path}")
        downloads.append(download(label, path, path.read_bytes()))

    slides = []
    images = {}
    steps = []
    plan = kwargs["slides"]
    with pymupdf.open(stream=content, filetype="pdf") as book:
        if len(plan) != len(book) or not plan or plan[0]["kind"] != "cover":
            raise ValueError("Expected one slide per PDF page, cover first")
        for number, (source, page) in enumerate(zip(plan, book), 1):
            key = f"page-{number:02d}"
            if source["number"] != number or source["id"] != key:
                raise ValueError(f"Out-of-order slide at {key}")
            if abs(page.rect.width - 842) > 2 or abs(page.rect.height - 595) > 2:
                raise ValueError(f"Expected landscape A4 at {key}")
            steps.extend(source["steps"])
            slides.append({
                "id": key, "number": number, "kind": source["kind"],
                "label": source["label"], "steps": source["steps"],
                "image": key, "links": page_links(page),
            })
            png = page.get_pixmap(dpi=kwargs["dpi"], alpha=False).tobytes("png")
            images[key] = "data:image/png;base64," + b64encode(png).decode("ascii")
    if steps != list(range(1, kwargs["step_count"] + 1)):
        raise ValueError("Incomplete or out-of-order assembly steps")
    payload = {
        "slides": slides, "images": images, "start": "page-01",
        "layout": "a4-landscape-four-step", "paper_mm": [297, 210],
        "step_count": kwargs["step_count"], "downloads": downloads,
    }
    template = Path(kwargs["template"]).read_text(encoding="utf-8")
    replacements = {
        "__TITLE__": escape(kwargs["title"]),
        "__PROJECT_URL__": escape(web_url(kwargs["project_url"])),
        "__DATA__": json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c"),
    }
    if any(template.count(k) != 1 for k in replacements) or "data.downloads" not in template:
        raise ValueError("Install the offline assembly viewer template with download support")
    html = re.sub("|".join(replacements), lambda m: replacements[m[0]], template)
    target.write_text(html, encoding="utf-8")
    return target
