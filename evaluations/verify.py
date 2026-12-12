"""Verify immutable fictional profiles and replay the published numeric claims."""
from __future__ import annotations
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
for cycle in ['cycle6','cycle7']:
    folder = root/cycle
    expected = json.loads((folder/'profiles-freeze.json').read_text(encoding='utf-8'))['sha256']
    assert hashlib.sha256((folder/'profiles.json').read_bytes()).hexdigest() == expected, cycle+' profiles changed'
    profiles = json.loads((folder/'profiles.json').read_text(encoding='utf-8'))['profiles']
    assert all(p.get('synthetic') for p in profiles), 'Only fictional profiles may be published here'
    grades = json.loads((folder/'labels.json').read_text(encoding='utf-8'))['grades']
    assert len(grades) == len({(g['org_id'],g['opportunity_uid']) for g in grades}), 'Duplicate labels'

with tempfile.TemporaryDirectory() as tmp:
    checks = [
        ('previous', ['--case-set','cycle7','--pipeline',str(root/'reference/cycle6_final'), '--corpus',str(root/'cycle7/original-corpus.json')], {'poor':13,'blocked':12,'conditional':4,'good':1}),
        ('code_only', ['--case-set','cycle7','--corpus',str(root/'cycle7/original-corpus.json')], {'poor':12,'blocked':12,'conditional':5,'good':1}),
        ('enriched', ['--case-set','cycle7'], {'poor':12,'blocked':11,'conditional':5,'good':2}),
        ('cycle6_original', ['--case-set','cycle6','--pipeline',str(root/'reference/cycle6_original'),'--corpus',str(root/'cycle6/original-corpus.json')], {'poor':22,'blocked':26,'conditional':5,'good':7}),
    ]
    for name,args,counts in checks:
        output=Path(tmp)/(name+'.json')
        subprocess.run([sys.executable,str(root/'run.py'),*args,'--output',str(output)],check=True,stdout=subprocess.DEVNULL)
        result=json.loads(output.read_text(encoding='utf-8'))
        assert result['counts']==counts,(name,result['counts'])
print('Profile freezes and all four published replay counts verified offline.')
