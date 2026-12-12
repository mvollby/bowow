from bowow_pipeline.models import Org, Opportunity
from bowow_pipeline.purpose_rules import evaluate_purpose


def org(**project):
    return Org('test','Test','US','','Nonprofit',project=project)


def clause(field='project.activities', operator='any', values=None, **extra):
    return {'field':field,'operator':operator,'values':values or ['scientific research'],
            'source_url':'https://example.org/call','quote':'This program supports scientific research.', **extra}


def evaluate(project, specification):
    opportunity=Opportunity('test','call','Example','Example',field_provenance={'purpose_requirements':specification})
    return evaluate_purpose(project,opportunity)


def test_unspecified_purpose_preserves_fallback():
    assert evaluate_purpose(org(),Opportunity('test','call','Example','Example')).status=='unstated'


def test_evidence_is_required():
    rule=clause();rule.pop('quote')
    assert evaluate(org(activities=['scientific research']),rule).status=='unknown'


def test_generic_education_does_not_establish_research():
    result=evaluate(org(activities=['community tutoring']),clause())
    assert result.status=='unknown'
    assert 'absence' in result.reasons[0]


def test_explicit_label_match_preserves_evidence():
    result=evaluate(org(activities=['Scientific-Research']),clause())
    assert result.status=='supported'
    assert result.evidence[0]['source_url']=='https://example.org/call'


def test_semantic_alias_needs_individual_source_review():
    rule=clause(aliases=[{'value':'clinical studies','as':'scientific research'}])
    assert evaluate(org(activities=['clinical studies']),rule).status=='unknown'
    rule['aliases'][0].update(source_url='https://example.org/call',quote='Research includes clinical studies.')
    assert evaluate(org(activities=['clinical studies']),rule).status=='supported'


def test_observed_exclusion_is_only_a_purpose_contradiction():
    assert evaluate(org(activities=['ecotourism']),clause(operator='none',values=['ecotourism'])).status=='contradicted'
    assert evaluate(org(activities=['habitat restoration']),clause(operator='none',values=['ecotourism'])).status=='unknown'


def test_scale_mismatch_is_explicit():
    rule=clause(field='project.scale',values=['national'])
    assert evaluate(org(scale='local'),rule).status=='contradicted'
    assert evaluate(org(),rule).status=='unknown'
    assert evaluate(org(scale='national'),rule).status=='supported'


def test_or_preserves_supported_alternative():
    spec={'any_of':[clause(),clause(values=['community training'])]}
    assert evaluate(org(activities=['community training']),spec).status=='supported'


def test_and_requires_every_clause():
    spec={'all_of':[clause(),clause(field='project.outcomes',values=['new scientific evidence'])]}
    assert evaluate(org(activities=['scientific research']),spec).status=='unknown'
    assert evaluate(org(activities=['scientific research'],outcomes=['new scientific evidence']),spec).status=='supported'


def test_scale_contradiction_does_not_defeat_alternative():
    spec={'any_of':[clause(field='project.scale',values=['national']),clause(field='project.scale',values=['local'])]}
    assert evaluate(org(scale='local'),spec).status=='supported'


def test_invalid_groups_and_fields_never_pass():
    assert evaluate(org(),{'any_of':[]}).status=='unknown'
    assert evaluate(org(),{'any_of':[clause()],'all_of':[clause()]}).status=='unknown'
    assert evaluate(org(),clause(field='project.country',values=['US'])).status=='unknown'
