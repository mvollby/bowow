"""Replay frozen synthetic cases offline. No ingestion, API keys or profile writes."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from datetime import date
from dataclasses import asdict, fields

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--case-set', choices=['cycle6', 'cycle7'], default='cycle7')
parser.add_argument('--pipeline', type=Path, default=ROOT.parent/'pipeline')
parser.add_argument('--output', type=Path)
parser.add_argument('--corpus', type=Path, help='Override the frozen corpus for a historical arm')
args = parser.parse_args()
sys.path.insert(0, str(args.pipeline.resolve()))
from bowow_pipeline.models import Org, Opportunity, days_until
from bowow_pipeline import match
fixture = ROOT/args.case_set
payload = json.loads((args.corpus or fixture/'corpus.json').read_text(encoding='utf-8'))
as_of = date.fromisoformat(payload['as_of'])
match.days_until = lambda value: days_until(value, as_of)
opportunities = [Opportunity(**o) for o in payload['opportunities']]
profiles = json.loads((fixture/'profiles.json').read_text(encoding='utf-8'))['profiles']
labels = {(g['org_id'],g['opportunity_uid']):g for g in json.loads((fixture/'labels.json').read_text(encoding='utf-8'))['grades']}
allowed = {f.name for f in fields(Org)}
output = {'as_of':as_of.isoformat(),'case_count':len(profiles),'corpus_count':len(opportunities),'cases':[]}
counts = {}
for profile in profiles:
    org = Org(**{k:v for k,v in profile.items() if k in allowed})
    ranked = match.rank(org, opportunities)[:5]
    rows = []
    for r in ranked:
        grade = labels.get((org.org_id,r.opportunity.uid),{}).get('grade','ungraded')
        counts[grade] = counts.get(grade,0)+1
        rows.append({'uid':r.opportunity.uid,'title':r.opportunity.title,
                     'rating':r.rating,'off_topic':r.off_topic,
                     'recommendation_status':getattr(r,'recommendation_status','legacy'),
                     'purpose_status':getattr(r,'purpose_status','unstated'),
                     'failed':r.failed,'unknown':r.unknown,'independent_grade':grade,
                     'components':[asdict(c) for c in r.components]})
    output['cases'].append({'org_id':org.org_id,'name':org.name,'split':profile['split'],'top5':rows})
slots = len(profiles)*5
output['fixed_slots'] = slots
output['counts'] = counts
output['good_at_5'] = counts.get('good',0)/slots if slots else 0
output['cases_with_good'] = sum(any(r['independent_grade']=='good' for r in c['top5']) for c in output['cases'])
output['cases_with_two_good'] = sum(sum(r['independent_grade']=='good' for r in c['top5'])>=2 for c in output['cases'])
text = json.dumps(output,ensure_ascii=False,indent=2)
if args.output:
    args.output.write_text(text+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in output.items() if k!='cases'}))
else:
    print(text)
