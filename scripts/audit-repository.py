"""Static source checks; reports locations, never suspected secret values."""
import ast
import json
import re
import subprocess
from pathlib import Path

from lxml import etree

root = Path(__file__).resolve().parents[1]
paths = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=root, text=True).splitlines()
patterns = [
    re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    re.compile(r'\b(?:AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|sk-proj-[A-Za-z0-9_-]{25,})\b'),
    re.compile(r'(?i)(?:api_key|db_password|admin_passwd|password)\s*=\s*[\'"](?!(?:replace-|mock|test|qa|\[))[A-Za-z0-9_!@#$%^&*+=-]{16,}[\'"]'),
]
findings = []
parsed = {'python': 0, 'xml': 0}
for name in sorted(set(paths)):
    if name.startswith('.local/'):
        findings.append({'file': name, 'line': 0, 'reason': 'private local file must not be tracked'})
        continue
    path = root / name
    if not path.is_file():
        continue
    if path.suffix.lower() in {'.png', '.webp', '.ico'}:
        continue  # Versioned technical logo variants.
    text = path.read_text(encoding='utf-8-sig')
    if path.suffix == '.py':
        ast.parse(text, filename=name)
        parsed['python'] += 1
    elif path.suffix == '.xml':
        etree.fromstring(text.encode('utf-8'), etree.XMLParser(resolve_entities=False, no_network=True))
        parsed['xml'] += 1
    for index, line in enumerate(text.splitlines(), 1):
        if any(pattern.search(line) for pattern in patterns):
            findings.append({'file': name, 'line': index})
history = subprocess.check_output(['git', 'log', '--all', '-p', '--format=commit:%h'], cwd=root).decode('utf-8', errors='replace')
history_findings = sum(any(pattern.search(line) for pattern in patterns) for line in history.splitlines() if line.startswith('+') and not line.startswith('+++'))
result = {'files_checked': len(set(paths)), 'parsed': parsed, 'secret_findings': findings, 'history_secret_findings': history_findings}
print(json.dumps(result, indent=2))
raise SystemExit(bool(findings or history_findings))
