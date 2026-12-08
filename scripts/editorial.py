"""Shared article parsing and deterministic editorial checks; no network or model calls."""
from pathlib import Path
import json
import re
from lxml import html
import markdown

ROOT = Path(__file__).resolve().parents[1]


def render(text):
    return markdown.markdown(text, extensions=['toc', 'fenced_code'])


def plain(text):
    tree = html.fragment_fromstring(render(text), create_parent='div')
    return '\n\n'.join(''.join(el.itertext()) for el in tree)


def body(text):
    return text.split('\n## Author note\n', 1)[0]


def words(text):
    return re.findall(r"\b[\w]+(?:[’'–-][\w]+)*\b", plain(body(text)))


def load_articles():
    return [(p, p.read_text(encoding='utf-8'), json.loads(p.with_suffix('.json').read_text()))
            for p in sorted((ROOT / 'articles').glob('*.md'))]


def check(text, meta):
    errors = []
    count = len(words(text))
    if not 1800 <= count <= 2500:
        errors.append(f'Body word count {count} outside 1800–2500')
    for label, pattern in [('one title', r'^# .+$'), ('sections', r'^## .+$'), ('subheadings', r'^### .+$')]:
        matches = re.findall(pattern, text, re.M)
        if not matches or (label == 'one title' and len(matches) != 1):
            errors.append(f'Missing/invalid {label}')
    for heading in ['Summary', 'Author note']:
        if f'\n## {heading}\n' not in text:
            errors.append(f'Missing {heading}')
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', meta.get('slug', '')):
        errors.append('Invalid slug')
    if not 120 <= len(meta.get('description', '')) <= 160:
        errors.append('Meta description outside editorial target 120–160 characters')
    text_plain = plain(body(text)).casefold()
    for keyword in meta.get('primary_keywords', []) + meta.get('secondary_keywords', []):
        if keyword.casefold() not in text_plain:
            errors.append(f'Missing keyword: {keyword}')
    links = re.findall(r'\[[^\]]+\]\((https://[^)]+)\)', text)
    if len(set(links)) < 5:
        errors.append('Fewer than five distinct source links')
    if re.search(r'<\s*(script|iframe)|javascript:', text, re.I):
        errors.append('Unsafe raw content')
    return {'word_count': count, 'source_links': len(set(links)),
            'meta_description_characters': len(meta.get('description', '')),
            'errors': errors, 'status': 'pass' if not errors else 'fail'}
