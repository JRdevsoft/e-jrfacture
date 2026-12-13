"""Read-only verification of the frozen DGII schema inventory.

Does not import Odoo, connect to a database, or modify schema files.
"""
import hashlib
import json
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
sources = (ROOT / 'docs/DGII_SOURCES.md').read_text(encoding='utf-8')
results = []
for path in sorted((ROOT / 'custom_addons/ejrf_ecf/data/xsd').glob('*.xsd')):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    tree = etree.parse(str(path), etree.XMLParser(resolve_entities=False, no_network=True))
    try:
        etree.XMLSchema(tree)
        status = 'COMPILES'
    except etree.XMLSchemaParseError:
        status = 'OFFICIAL_SCHEMA_INVALID'
    results.append({'file': path.name, 'sha256': digest, 'frozen_hash_matches': digest in sources, 'status': status})
print(json.dumps(results, indent=2, ensure_ascii=False))
assert len(results) == 15 and all(item['frozen_hash_matches'] for item in results)
assert {item['file'] for item in results if item['status'] == 'OFFICIAL_SCHEMA_INVALID'} == {'ACECF v.1.0.xsd', 'RFCE 32 v.1.0.xsd', 'e-CF 31 v.1.0.xsd'}
