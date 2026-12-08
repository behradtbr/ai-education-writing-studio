"""Generate local HTML, linked Word documents and exact-body text from editorial sources."""
import hashlib
import json
from html import escape
from pathlib import Path
from lxml import html
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt
from editorial import ROOT, body, check, load_articles, plain, render


def hyperlink(paragraph, label, url):
    relationship = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    link = OxmlElement('w:hyperlink')
    link.set(qn('r:id'), relationship)
    run = OxmlElement('w:r')
    props = OxmlElement('w:rPr')
    style = OxmlElement('w:rStyle')
    style.set(qn('w:val'), 'Hyperlink')
    props.append(style)
    run.append(props)
    text = OxmlElement('w:t')
    text.text = label
    run.append(text)
    link.append(run)
    paragraph._p.append(link)


def inline(paragraph, node):
    if node.text:
        paragraph.add_run(node.text)
    for child in node:
        if child.tag == 'a':
            hyperlink(paragraph, ''.join(child.itertext()), child.get('href'))
        elif child.tag == 'code':
            paragraph.add_run(''.join(child.itertext())).font.name = 'Courier New'
        else:
            inline(paragraph, child)
        if child.tail:
            paragraph.add_run(child.tail)


def word_export(text, meta, target):
    doc = Document()
    section = doc.sections[0]
    section.left_margin = section.right_margin = Inches(0.9)
    normal = doc.styles['Normal']
    normal.font.name = 'Calibri'
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(8)
    doc.core_properties.title = meta['title']
    doc.core_properties.author = 'AI-assisted editorial draft; byline pending'
    doc.add_paragraph(meta['kind'] + ' · Editorial draft · Copyscape pending', 'Subtitle')
    doc.add_paragraph('Suggested slug: ' + meta['slug'])
    doc.add_paragraph('Meta description: ' + meta['description'])
    doc.add_paragraph('Primary keywords: ' + ', '.join(meta['primary_keywords']))
    doc.add_paragraph('Secondary keywords: ' + ', '.join(meta['secondary_keywords']))
    for node in html.fragment_fromstring(render(text), create_parent='div'):
        if node.tag in ('h1', 'h2', 'h3'):
            doc.add_heading(''.join(node.itertext()), level=int(node.tag[1]))
        else:
            inline(doc.add_paragraph(), node)
    doc.save(target)


def page(title, description, content):
    return f'''<!doctype html>
<html lang="en" dir="ltr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{escape(description, quote=True)}">
<meta name="robots" content="noindex, nofollow"><title>{escape(title)} | Fieldnotes</title>
<link rel="stylesheet" href="style.css"></head><body>
<a class="skip" href="#main">Skip to content</a>
<header><a class="brand" href="index.html">Fieldnotes <span>/ AI education</span></a><span class="edition">Editorial collection · November 2026</span></header>
{content}
<footer>Original AI-assisted drafts · Publication approval and Copyscape verification pending</footer>
</body></html>'''


def main():
    preview, exports = ROOT / 'preview', ROOT / 'exports'
    preview.mkdir(exist_ok=True)
    exports.mkdir(exist_ok=True)
    articles = load_articles()
    results = {}
    cards = []
    for index, (path, text, meta) in enumerate(articles, 1):
        result = check(text, meta)
        results[path.name] = result
        if result['errors']:
            raise ValueError(f'{path}: {result["errors"]}')
        slug = meta['slug']
        word_export(text, meta, exports / f'{slug}.docx')
        (exports / f'{slug}.txt').write_text(plain(body(text)) + '\n')
        md = __import__('markdown').Markdown(extensions=['toc'])
        article = md.convert(text)
        download = f'<a href="../exports/{slug}.docx" download>Download Word</a> <a href="../exports/{slug}.txt" download>Article text</a>'
        content = f'''<div class="reading-layout"><aside><a href="index.html">← All articles</a><p class="eyebrow">On this page</p><nav aria-label="Article contents">{md.toc}</nav></aside>
<main id="main" tabindex="-1"><div class="article-meta">{escape(meta['kind'])} · {result['word_count']:,} words · {max(1, round(result['word_count']/220))} min read</div>
<article>{article}</article><section class="editorial-note" aria-label="Editorial details"><h2>Editorial details</h2>
<p><strong>Suggested slug:</strong> {escape(slug)}</p><p><strong>Meta description:</strong> {escape(meta['description'])}</p>
<p><strong>Primary keywords:</strong> {escape(', '.join(meta['primary_keywords']))}</p>
<p><strong>Secondary keywords:</strong> {escape(', '.join(meta['secondary_keywords']))}</p>
<p>Draft for review. Copyscape verification is pending.</p><div class="downloads">{download}</div></section></main></div>'''
        (preview / f'{slug}.html').write_text(page(meta['title'], meta['description'], content))
        cards.append(f'''<li><span class="number">0{index}</span><div><p class="eyebrow">{escape(meta['kind'])} · {result['word_count']:,} words</p>
<h2><a href="{slug}.html">{escape(meta['title'])}</a></h2><p>{escape(meta['description'])}</p>
<a class="read-link" href="{slug}.html">Read article <span aria-hidden="true">↗</span></a></div></li>''')
    (preview / 'index.html').write_text(page('Ideas worth understanding', 'Three researched long-form articles that explain AI concepts, from retrieval and generalization to transformer attention.', f'''
<main id="main" tabindex="-1" class="collection"><section class="intro"><p class="eyebrow">The learning series / 01</p>
<h1>Ideas worth<br><em>understanding.</em></h1><p class="lede">AI explained with care. Three long-form articles that follow the mechanism, test the assumptions, and make room for nuance.</p>
<p class="status">Review edition · One initial article + two original samples</p></section>
<ol class="articles">{''.join(cards)}</ol><section class="collection-note"><h2>Research you can follow</h2><p>Academic papers and first-party engineering sources are linked throughout. Worked examples are labeled, and every article includes a research note.</p><p>These drafts await editorial acceptance and external plagiarism verification.</p></section></main>'''))
    evidence = ROOT / 'docs/evidence'
    evidence.mkdir(exist_ok=True)
    (evidence / 'editorial-checks.json').write_text(json.dumps(results, indent=2) + '\n')
    files = sorted(list((ROOT / 'articles').glob('*')) + list(preview.glob('*')) + list(exports.glob('*')))
    (evidence / 'artifact-hashes.json').write_text(json.dumps({str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}, indent=2) + '\n')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
