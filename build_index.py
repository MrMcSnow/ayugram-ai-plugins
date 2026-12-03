#!/usr/bin/env python3
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
entries = []
seen = set()
for path in sorted((ROOT / 'plugins').rglob('*.plugin')):
    data = path.read_bytes()
    meta = {}
    for node in ast.parse(data.decode('utf-8')).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.startswith('__') and target.id.endswith('__'):
                    meta[target.id[2:-2]] = ast.literal_eval(node.value)
    for key in ('id', 'name', 'version'):
        if not isinstance(meta.get(key), str) or not meta[key]:
            raise ValueError(f'{path}: missing {key}')
    if meta['id'] in seen:
        raise ValueError(f'Duplicate ID: {meta["id"]}')
    seen.add(meta['id'])
    fields = ('id', 'name', 'version', 'description', 'author', 'icon', 'app_version', 'sdk_version', 'requirements', 'category')
    entries.append({**{k: meta[k] for k in fields if k in meta}, 'file': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data)})
index = {'schema': 1, 'name': 'AyuGram AI Plugins', 'description': 'Experimental ChatGPT bridge for AyuGram / exteraGram.', 'plugins': entries}
(ROOT / 'extera-plugins.json').write_text(json.dumps(index, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'Indexed {len(entries)} plugin(s).')
