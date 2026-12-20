"""Check repository links and untouched experiment snapshot."""
import hashlib
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

root = Path(__file__).resolve().parents[1]
research = root / 'research' / 'architecture-02'
count = 0
for row in (research / 'SHA256SUMS').read_text().splitlines():
    digest, filename = row.split(maxsplit=1)
    if hashlib.sha256((research / filename).read_bytes()).hexdigest() != digest:
        raise SystemExit(f'Changed research fixture: {filename}')
    count += 1
for source in root.rglob('*.md'):
    if any(p.startswith('.') for p in source.relative_to(root).parts):
        continue
    for target in re.findall(r'\]\(([^)]+)\)', re.sub(r'^    .*$', '', source.read_text(), flags=re.M)):
        url = urlsplit(target)
        if not url.scheme and url.path and not (source.parent / unquote(url.path)).exists():
            raise SystemExit(f'Broken link: {source} -> {target}')
print(f'Local documentation links and {count} research files verified')
