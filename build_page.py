"""Writes index.html from page_template.html with the data from bes_w29_summary.json inlined."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT / 'bes_w29_summary.json').read_text())
payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
fragment = (ROOT / 'page_template.html').read_text().replace('__DATA__', payload)

head, sep, body = fragment.partition('</style>')
page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        + head + sep + '\n</head>\n<body>\n' + body + '\n</body>\n</html>\n')
(ROOT / 'index.html').write_text(page)
print('index.html', len(page.encode()), 'bytes')

if '--fragment' in sys.argv:
    out = Path(sys.argv[sys.argv.index('--fragment') + 1])
    out.write_text(fragment)
    print(out, len(fragment.encode()), 'bytes')
