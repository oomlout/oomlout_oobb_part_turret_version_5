"""Offline A4 page viewer generated from the same pages and links as the PDF."""
from presentation.scripts.assembly_offline import publish_offline_guide
import copy
import hashlib
import json
from pathlib import Path
import fitz


def publish(**kwargs):
    kwargs = copy.deepcopy(kwargs)
    output = Path(kwargs['output'])
    data = kwargs['data']
    book = data['book']
    if not book.get('viewer_enabled', True):
        return
    assert book['viewer_layout'] == 'a4-landscape-four-step'
    per_page = data['style']['columns'] * data['style']['rows']
    assert per_page == 4 and data['style']['page_mm'] == [297, 210]
    slides = []
    with fitz.open(output/'assembly_instructions.pdf') as pdf:
        for index, (spec, page) in enumerate(zip(data['book_pages'], pdf), 1):
            key = f'page-{index:02d}'
            kind = spec['kind']
            numbers = []
            if kind == 'instructions':
                first = spec['group'] * per_page + 1
                last = min(first + per_page - 1, len(data['steps']))
                numbers = list(range(first, last + 1))
                label = f'Steps {first}-{last}'
            elif kind == 'summary':
                label = 'Completed assembly'
            else:
                label = {'cover':'Cover', 'details':'Project details', 'parts':'Parts', 'back':'Back cover', 'spacer':spec.get('title', '')}[kind]
            slides.append(dict(id=key,label=label,number=index,kind=kind,steps=numbers))
    target=publish_offline_guide(pdf=output/"assembly_instructions.pdf",slides=slides,
        title=book["cover_title"]+" | Assembly instructions",project_url=book["holder_url"],
        step_count=len(data["steps"]),attachments={"Parts list":output/"parts.csv"},dpi=110)
    target.write_bytes(target.read_bytes().replace(b"\r\n",b"\n"))
    report_path = output/'validation.json'
    report = json.loads(report_path.read_text())
    report.update(html_sha256=hashlib.sha256(target.read_bytes()).hexdigest(), html_slides=len(slides), html_steps=len(data['steps']), html_self_contained=True, html_layout=book['viewer_layout'], html_instruction_page_steps=[s['steps'] for s in slides if s['kind']=='instructions'])
    report_path.write_text(json.dumps(report, indent=2))
