"""Acceptance checks for the content bundle and actual generated exports."""
import json
import math
import re
import sys
from pathlib import Path
from zipfile import ZipFile
import pytest
from lxml import etree, html

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from editorial import body, check, load_articles, plain, words

ARTICLES = load_articles()


@pytest.mark.parametrize('path,text,meta', ARTICLES, ids=[x[0].stem for x in ARTICLES])
def test_article_meets_measurable_brief(path, text, meta):
    assert not check(text, meta)['errors']
    assert len(plain(body(text))) > 9000
    assert 'Copyscape' in text.split('## Author note')[1]


def test_approved_rag_keywords_and_unique_slugs():
    assert len({meta['slug'] for _, _, meta in ARTICLES}) == 3
    meta = ARTICLES[0][2]
    assert meta['primary_keywords'] == ['Retrieval-Augmented Generation (RAG)', 'How RAG Works']
    assert len(meta['secondary_keywords']) == 9
    assert 'Client supplied' in meta['keyword_status']


def test_validator_rejects_short_body():
    assert any('word count' in e for e in check('# Tiny\n\nText.', ARTICLES[0][2])['errors'])


@pytest.mark.parametrize('field,value,error', [
    ('slug', '../bad', 'Invalid slug'),
    ('description', 'Short', 'Meta description'),
    ('primary_keywords', ['nonexistent-unapproved-phrase'], 'Missing keyword'),
])
def test_validator_rejects_invalid_metadata(field, value, error):
    meta = dict(ARTICLES[0][2])
    meta[field] = value
    assert any(error in e for e in check(ARTICLES[0][1], meta)['errors'])


def test_word_counter_excludes_notes_and_link_urls():
    assert len(words('# Title\n\nA [source](https://example.test/a-very-long-url).\n\n## Author note\nNot counted.')) == 3


@pytest.mark.parametrize('path,text,meta', ARTICLES, ids=[x[0].stem for x in ARTICLES])
def test_exports_preserve_article_and_hyperlinks(path, text, meta):
    slug = meta['slug']
    assert (ROOT / f'exports/{slug}.txt').read_text().strip() == plain(body(text))
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(ROOT / f'exports/{slug}.docx') as z:
        tree = etree.fromstring(z.read('word/document.xml'))
        exported_text = '\n'.join(''.join(p.itertext('{'+ns['w']+'}t')) for p in tree.findall('.//w:p',ns))
        original_tree = html.fragment_fromstring(__import__('editorial').render(text), create_parent='div')
        for el in original_tree:
            assert ''.join(el.itertext()) in exported_text
        relations = etree.fromstring(z.read('word/_rels/document.xml.rels'))
        exported_urls = {r.get('Target') for r in relations if r.get('TargetMode') == 'External'}
        source_urls = set(re.findall(r'\[[^\]]+\]\((https://[^)]+)\)', text))
        assert source_urls == exported_urls


def test_all_generated_local_links_and_anchors_exist():
    for p in (ROOT / 'preview').glob('*.html'):
        tree = html.fromstring(p.read_text())
        assert tree.get('lang') == 'en'
        assert tree.xpath('//main[@id="main"]')
        assert len(tree.xpath('//h1')) == 1
        assert tree.xpath('//meta[@name="robots"]/@content') == ['noindex, nofollow']
        for link in tree.xpath('//a/@href') + tree.xpath('//link/@href'):
            if link.startswith('https://'):
                continue
            filename, _, anchor = link.partition('#')
            target = (p.parent / filename).resolve() if filename else p
            assert target.exists(), (p, link)
            if anchor:
                assert html.fromstring(target.read_text()).xpath('//*[@id=$id]',id=anchor)


def test_attention_and_classification_example_arithmetic():
    weights = [math.exp(x)/sum(math.exp(y) for y in (2,1,0)) for x in (2,1,0)]
    assert weights == pytest.approx([.665241,.244728,.090031],abs=.000001)
    assert [weights[0]+weights[2], 2*weights[1]+weights[2]] == pytest.approx([.755272,.579487],abs=.000001)
    assert (1000-10)/1000 == .99


def test_every_source_has_recorded_research_scope():
    records = json.loads((ROOT / 'docs/evidence/source-register.json').read_text())
    expected = {(p.stem, url) for p,text,_ in ARTICLES for url in re.findall(r'\[[^\]]+\]\((https://[^)]+)\)',text)}
    actual = {(r['article'],r['url']) for r in records}
    assert expected == actual
    assert all(r['inspection_scope'] and r['supported_claim'] for r in records)
