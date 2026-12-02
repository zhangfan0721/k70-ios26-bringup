#!/usr/bin/env python3
"""Verify publisher rejects credential-shaped data but not its own regex source."""
import ast,json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1];p=root/'scripts/publish-mmu-review.py';raw=p.read_bytes();tree=ast.parse(raw)
patterns=[]
for node in ast.walk(tree):
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr=='search' and node.args and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,bytes):patterns.append(node.args[0].value)
assert len(patterns)==1;pattern=re.compile(patterns[0]);assert pattern.search(raw) is None
for fake in [b'ghp_'+b'A'*36,b'github_pat_'+b'B'*70,b'-----BEGIN '+b'RSA '+b'PRIVATE KEY-----',b'-----BEGIN '+b'OPENSSH '+b'PRIVATE KEY-----']:
    assert pattern.search(fake)
result={'publisher_self_source_passed':True,'synthetic_sensitive_patterns_rejected':4,'credentials_read_or_printed':False}
(root/'evidence/mmu-local-20261202/publish-scan-tests.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
