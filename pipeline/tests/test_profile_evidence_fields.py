from bowow_pipeline.requirements import validate_context, evaluate_requirements
from bowow_pipeline.models import Org, Opportunity


def test_income_does_not_establish_three_year_average():
    details={'annual_income':100000,'annual_expenses':95000,'currency':'USD'}
    assert validate_context(details,'applicant_details') == ''
    org=Org('o','Example','US','','Nonprofit',applicant_details=details)
    opp=Opportunity('test','income','Income requirement','Example',requirements=[{
        'field':'applicant_details.average_annual_income_3years','operator':'min',
        'value':80000,'currency':'USD','source_url':'https://example.org/criteria',
        'quote':'Average income over the last three years must be at least USD80,000.'}])
    passed,failed,unknown=evaluate_requirements(org,opp)
    assert unknown and not failed and not passed


def test_project_outcome_and_scale_input():
    assert validate_context({'outcomes':['improved digital access'],'scale':'local'},'project') == ''
    assert validate_context({'scale':'vague'},'project')
    assert validate_context({'outcomes':'national guidance'},'project')


def test_exclusive_named_applicant_not_generic_nonprofit():
    org=Org('o','Unrelated Community Group','US','','Nonprofit')
    opp=Opportunity('test','sole','Single recipient','Example',requirements=[{
        'field':'name','operator':'equals','value':'Named Research Hospital',
        'source_url':'https://example.org/sole-source',
        'quote':'Only Named Research Hospital is eligible to apply.'}])
    _,failed,_=evaluate_requirements(org,opp)
    assert failed


def test_unknown_required_purpose_is_not_silently_replaced_by_keyword_score():
    from bowow_pipeline.match import score_match
    org=Org('o','Community education','US','','Nonprofit',project={'activities':['local workshops']})
    opp=Opportunity('test','purpose','Community education','Example',summary='Education workshops',
        regions=['US'],applicant_types=['Nonprofit'],field_provenance={'purpose_requirements':{
            'field':'project.outcomes','operator':'any','values':['national clinical guidance'],
            'source_url':'https://example.org/criteria','quote':'Develop national clinical guidance.'}})
    result=score_match(org,opp)
    assert result.purpose_status=='unknown'
    assert result.recommendation_status=='needs_verification'
    assert result.purpose_reasons
    assert not any(label=='Project purpose' for label,_ in result.unknown)
    assert 'descriptive similarity only' in next(c for c in result.components if c.name=='topic').explanation
    assert not result.failed


def test_missing_purpose_field_cannot_promote_an_unrelated_specialist_award():
    from bowow_pipeline.match import score_match
    org=Org('o','Example','US','','Nonprofit',project={'activities':['adult literacy']})
    opp=Opportunity('test','specialist','Biomedical research clinical trial','Example',
        summary='Training and education',regions=['US'],applicant_types=['Nonprofit'],
        field_provenance={'purpose_requirements':{'field':'project.outcomes','operator':'any',
            'values':['clinical findings'],'source_url':'https://example.org/criteria',
            'quote':'Advance clinical findings.'}})
    result=score_match(org,opp)
    assert result.purpose_status=='unknown'
    assert result.off_topic
    assert result.recommendation_status=='low_fit'
    assert result.rating < 4


def test_partial_local_benefit_rule_is_not_an_exclusive_project_address():
    org=Org('o','Example','CA','','Nonprofit',project={'municipality':'Nearby Town'})
    opp=Opportunity('test','city','Community benefit','Example',requirements=[{
        'field':'project.municipality','operator':'equals','value':'Example City',
        'exhaustive':False,'source_url':'https://example.org/criteria',
        'quote':'Projects must benefit Example City residents.'}])
    _,failed,unknown=evaluate_requirements(org,opp)
    assert unknown and not failed
