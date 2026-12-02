"""Build flair-combi.html from combi_template.html and the day's data file.

Usage: python3 build_combi.py 2026-12-02 [review.json]
The optional review file holds yesterday's picks and their results.
"""
import json, sys, pathlib

here = pathlib.Path(__file__).parent
date = sys.argv[1]
data = json.loads((here / 'data' / f'{date}.json').read_text())
rv = here / 'data' / f'review-{date}.json'
if len(sys.argv) > 2:
    rv = pathlib.Path(sys.argv[2])
if rv.exists():
    data['review'] = json.loads(rv.read_text())
payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
html = (here / 'combi_template.html').read_text().replace('/*DATA*/', payload)
(here / 'flair-combi.html').write_text(html)
print('flair-combi.html', len(html) // 1024, 'KB')
