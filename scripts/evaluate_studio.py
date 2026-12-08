"""Reproducible small development retrieval evaluation; never a held-out quality claim."""
import json
from pathlib import Path
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio.core import Store, Brief, prepare

cases=json.loads((ROOT/'evals/retrieval-golden.json').read_text())
rows=[]
with tempfile.TemporaryDirectory() as directory:
    store=Store(Path(directory)/'evaluation.sqlite')
    refs=[r['id'] for r in store.all('refs')]
    for case in cases:
        try:
            result=prepare(Brief(topic=case['query'],source_ids=refs),store)
        except ValueError:
            result=[]
        docs=list(dict.fromkeys(c['source_id'] for c in result))
        expected=case['expected']
        rank=docs.index(expected)+1 if expected in docs else None
        rows.append({**case,'retrieved_docs':docs,'rank':rank,
                     'hit_at_3':bool(rank and rank<=3) if expected else None,
                     'reciprocal_rank':1/rank if rank else 0,
                     'abstained':not result})
answerable=[r for r in rows if r['expected']]
unanswerable=[r for r in rows if not r['expected']]
report={'scope':'10 manually constructed development questions, 3 editorial reference documents; document-level metrics. Not held-out or semantic correctness evidence.',
    'method':'BM25-style lexical scoring with limited explicit Persian/English aliases; six paragraph chunks, deduplicated document rank',
    'hit_at_3':sum(r['hit_at_3'] for r in answerable)/len(answerable),
    'mrr':sum(r['reciprocal_rank'] for r in answerable)/len(answerable),
    'unanswerable_abstention':sum(r['abstained'] for r in unanswerable)/len(unanswerable),'cases':rows}
(ROOT/'docs/evidence/studio-retrieval.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))
