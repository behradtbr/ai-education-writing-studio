"""Package the delivered content, preview, documentation and reproducible tooling."""
from zipfile import ZIP_DEFLATED, ZipFile
from editorial import ROOT

folders = ['articles', 'exports', 'preview', 'docs', 'scripts', 'tests', 'studio', 'evals']
files = [ROOT / p for p in ['README.md', 'requirements.txt', 'requirements-dev.txt', 'requirements-studio.txt', 'requirements-inference.txt', '.env.example']]
for folder in folders:
    files.extend(p for p in (ROOT / folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
archive = ROOT / 'long-form-ai-education-delivery.zip'
with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as z:
    for p in sorted(files):
        z.write(p, p.relative_to(ROOT))
with ZipFile(archive) as z:
    assert z.testzip() is None
    assert len([n for n in z.namelist() if n.endswith('.docx')]) == 3
    assert len([n for n in z.namelist() if n.startswith('preview/') and n.endswith('.html')]) == 4
    assert 'studio/static/index.html' in z.namelist()
print(f'{archive.name}: {len(files)} files, {archive.stat().st_size:,} bytes; archive integrity verified')
