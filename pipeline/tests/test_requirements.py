import sqlite3

from bowow_pipeline.api import _org_from_payload, _match_payload
from bowow_pipeline.models import Org, Opportunity
from bowow_pipeline.requirements import evaluate_requirements
from bowow_pipeline.store import Store


def org(**kwargs):
    return Org('test', 'Fictional', 'US', '', 'Nonprofit', **kwargs)


def opportunity(rule):
    return Opportunity('test','1','Community grant','Funder',requirements=[rule])


def rule(field, operator, value, **kwargs):
    return dict(field=field, operator=operator, value=value,
                source_url='https://example.org/criteria', quote='Example source evidence.', **kwargs)


def test_project_country_is_distinct_from_applicant_country():
    passed, failed, unknown = evaluate_requirements(org(project={'country':'CO'}), opportunity(rule('project.country','in',['CO'])))
    assert passed == ['project.country']
    assert not failed and not unknown


def test_missing_explicit_project_location_stays_unknown():
    _,failed,unknown=evaluate_requirements(org(), opportunity(rule('project.country','in',['CO'])))
    assert not failed and unknown


def test_cost_exclusion_and_currency_are_real_constraints():
    profile=org(project={'costs':[{'category':'training','amount':2000}], 'requested_amount':15000,'currency':'USD'})
    _,failed,unknown=evaluate_requirements(profile,opportunity(rule('project.costs','none',['training'])))
    assert failed and not unknown
    _,failed,unknown=evaluate_requirements(profile,opportunity(rule('project.requested_amount','max',10000,currency='CAD')))
    assert unknown and not failed
    _,failed,unknown=evaluate_requirements(profile,opportunity(rule('project.requested_amount','max',10000,currency='USD')))
    assert failed and not unknown


def test_unsupported_and_unevidenced_rules_never_pass():
    for r in [dict(field='project.country',operator='in',value=['US']),rule('missing','equals',True),rule('project.country','magic',['US'])]:
        passed,failed,unknown=evaluate_requirements(org(project={'country':'US'}),opportunity(r))
        assert unknown and not passed and not failed


def test_explicit_zero_paid_staff_is_known():
    passed,failed,unknown=evaluate_requirements(org(applicant_details={'paid_staff':0}),opportunity(rule('applicant_details.paid_staff','max',0)))
    assert passed and not failed and not unknown


def test_project_and_rules_survive_storage_and_update(tmp_path):
    path=tmp_path/'profiles.db'
    store=Store(path)
    profile=org(project={'country':'CO','requested_amount':1000,'currency':'USD'},applicant_details={'legal_years':3})
    store.upsert_org(profile)
    grant=opportunity(rule('project.country','in',['CO']))
    store.upsert_opportunity(grant)
    profile.project['requested_amount']=2000
    store.upsert_org(profile)
    store.close()
    store=Store(path)
    assert store.find_org('test').project['requested_amount']==2000
    assert store.find_org('test').applicant_details['legal_years']==3
    assert store.all_opportunities()[0].requirements==grant.requirements
    store.close()


def test_legacy_database_migrates_without_losing_profile(tmp_path):
    path=tmp_path/'legacy.db'
    conn=sqlite3.connect(path)
    conn.execute('CREATE TABLE org (org_id TEXT PRIMARY KEY,name TEXT,country TEXT,region TEXT,applicant_type TEXT,registry_id TEXT,status TEXT,revenue REAL,program_expense REAL,categories TEXT,mission TEXT,beneficiaries TEXT,website TEXT,synthetic INTEGER,first_seen TEXT)')
    conn.execute("INSERT INTO org VALUES ('old','Old','CA','ON','Nonprofit','','',NULL,NULL,'[]','','','',0,'2026-01-01')")
    conn.commit();conn.close()
    store=Store(path)
    profile=store.find_org('old')
    assert profile.country=='CA' and profile.project=={} and profile.applicant_details=={}
    store.upsert_org(profile)
    store.close()


def test_api_validates_and_round_trips_context_without_country_default():
    profile,error=_org_from_payload({'name':'Fictional','project':{'country':'CO','requested_amount':1000,'currency':'USD','beneficiaries':'Rural youth'},'applicant_details':{'paid_staff':0}},None)
    assert not error and profile.country=='' and profile.project['country']=='CO'
    assert profile.applicant_type==''
    for bad in [{'requested_amount':float('nan')},{'currency':'usd'},{'start':'2027-02-30'},{'paid_staff':True}]:
        section='applicant_details' if 'paid_staff' in bad else 'project'
        _,error=_org_from_payload({'name':'Bad',section:bad},None)
        assert error


def test_api_context_patch_preserves_omitted_fields_and_rejects_bad_merge():
    profile=org(project={'requested_amount':1000,'total_budget':1500,'currency':'USD'})
    updated,error=_org_from_payload({'project':{'requested_amount':1200}},profile)
    assert not error and updated.project['currency']=='USD'
    _,error=_org_from_payload({'project':{'requested_amount':2000}},profile)
    assert error and profile.project['requested_amount']==1200


def test_nonprofit_does_not_imply_tax_exemption():
    _,failed,unknown=evaluate_requirements(org(),opportunity(rule('applicant_details.legal_status','equals','501c3')))
    assert unknown and not failed
    passed,failed,unknown=evaluate_requirements(org(applicant_details={'legal_status':'501c3'}),opportunity(rule('applicant_details.legal_status','equals','501c3')))
    assert passed and not unknown and not failed


def test_reingest_keeps_rules_only_while_source_fields_are_unchanged():
    store=Store(':memory:')
    grant=opportunity(rule('project.country','in',['CO']))
    store.upsert_opportunity(grant)
    fresh=Opportunity('test','1','Community grant','Funder')
    assert store.upsert_opportunity(fresh)=='unchanged'
    assert store.all_opportunities()[0].requirements==grant.requirements
    changed=Opportunity('test','1','Community grant','Funder',eligibility_raw='Changed eligible countries require fresh review.')
    assert store.upsert_opportunity(changed)=='updated'
    assert store.all_opportunities()[0].requirements==[]
    store.close()


def test_local_geography_and_public_charity_facts_require_explicit_values(tmp_path):
    profile,error=_org_from_payload({
        'name':'Fictional Tacoma charity',
        'country':'US',
        'applicant_type':'Nonprofit',
        'project':{'country':'US','region':'WA','municipality':'Tacoma'},
        'applicant_details':{'legal_status':'501c3'},
    },None)
    assert not error
    requirements=[rule('project.county','equals','Pierce'),
                  rule('applicant_details.public_charity_status','in',['509a1','509a2'])]
    grant=Opportunity('test','county','Local grant','Funder',requirements=requirements)
    passed,failed,unknown=evaluate_requirements(profile,grant)
    assert len(unknown)==2 and not failed and not passed
    updated,error=_org_from_payload({
        'project':{'county':'Pierce'},
        'applicant_details':{'public_charity_status':'509a1'},
    },profile)
    assert not error
    store=Store(tmp_path/'local.db')
    store.upsert_org(updated)
    loaded=store.find_org(updated.org_id)
    assert loaded.project=={'country':'US','region':'WA','municipality':'Tacoma','county':'Pierce'}
    assert loaded.applicant_details=={'legal_status':'501c3','public_charity_status':'509a1'}
    passed,failed,unknown=evaluate_requirements(loaded,grant)
    assert len(passed)==2 and not failed and not unknown
    store.close()
