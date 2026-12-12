from datetime import date, timedelta

import pytest

from bowow_pipeline.match import score_match
from bowow_pipeline.models import Opportunity, Org
from bowow_pipeline.scope import inferred_scope


def org(**changes):
    values = dict(org_id='example', name='Example', country='US', region='',
                  applicant_type='Nonprofit', project={'country':'US', 'activities':['adult literacy']})
    values.update(changes)
    return Org(**values)


def opportunity(**changes):
    values = dict(source='test', native_id='example', title='Community program',
                  funder_name='Example', source_url='https://example.org/call',
                  summary='Adult literacy and community education',
                  regions=['United States'], applicant_types=['Nonprofit'],
                  route='Open call', deadline=(date.today()+timedelta(days=90)).isoformat())
    values.update(changes)
    return Opportunity(**values)


def test_audience_location_is_separate_from_applicant_and_project_country():
    grant=opportunity(eligibility_raw='We seek diverse audiences within Libya. U.S. organizations may apply.')
    missing=score_match(org(),grant)
    assert any(label=='Audience geography' for label,_ in missing.unknown)
    assert not any(label=='Audience geography' for label,_ in missing.failed)
    local=score_match(org(project={'country':'US','beneficiary_countries':['US']}),grant)
    assert any(label=='Audience geography' for label,_ in local.failed)
    intended=score_match(org(project={'country':'US','beneficiary_countries':['LY']}),grant)
    assert 'Audience geography' in intended.passed


def test_direct_project_scope_does_not_become_applicant_country_restriction():
    grant=opportunity(eligibility_raw='Projects must be implemented in Colombia.')
    allowed=score_match(org(country='CA',project={'country':'CO'}),grant)
    assert not any(label=='Geography' for label,_ in allowed.failed)
    assert 'Project geography' in allowed.passed
    blocked=score_match(org(project={'country':'CA'}),grant)
    assert any(label=='Project geography' for label,_ in blocked.failed)


def test_applicant_country_list_replaces_ambiguous_legacy_country():
    grant=opportunity(eligibility_raw='The following entities, from Spain, Andorra, or the United States, are eligible to apply: nonprofit organizations.')
    result=score_match(org(country='ES'),grant)
    assert not any(label in {'Geography','Applicant geography'} for label,_ in result.failed)
    assert 'Applicant geography' in result.passed


def test_country_in_title_or_background_is_not_a_rule():
    grant=opportunity(title='Embassy of Japan program in Colombia',
                      summary='Previous participants visited Colombia. We welcome all communities.')
    assert inferred_scope(grant)==([],[])


def test_negated_and_unresolved_scope_never_becomes_an_exclusion():
    negated=opportunity(eligibility_raw='We do not seek audiences within Colombia.')
    rules,unknown=inferred_scope(negated)
    assert not rules
    assert unknown
    ambiguous=score_match(org(),opportunity(eligibility_raw='Projects must be implemented in Latin America.'))
    assert any(label=='Project geography' for label,_ in ambiguous.unknown)
    assert not any(label=='Project geography' for label,_ in ambiguous.failed)


def test_non_geographic_usage_is_ignored():
    grant=opportunity(eligibility_raw='Projects must be implemented in good faith. We welcome participants in scientific activities.')
    assert inferred_scope(grant)==([],[])


def test_inferred_rule_uses_visible_source_excerpt_and_url():
    grant=opportunity(eligibility_raw='Projects must take place in Canada.')
    rules,_=inferred_scope(grant)
    assert rules[0]['quote'] in grant.eligibility_raw
    assert rules[0]['source_url']==grant.source_url


def test_distant_placeholder_date_stays_unknown_without_becoming_expired():
    grant=opportunity(deadline='2099-01-01')
    result=score_match(org(),grant)
    assert any(label=='Deadline' for label,_ in result.unknown)
    assert not any(label=='Deadline' for label,_ in result.failed)
    timing=next(c for c in result.components if c.name=='timing')
    assert timing.score is None


def test_invalid_date_does_not_pass_deadline_gate():
    result=score_match(org(),opportunity(deadline='not-a-date'))
    assert any(label=='Deadline' for label,_ in result.unknown)
    assert 'Deadline' not in result.passed


def test_explicit_unrestricted_purpose_uses_compatibility_not_keyword_fit():
    grant=opportunity(title='Small community ideas', summary='Creative ideas of any topic.',
        field_provenance={'purpose_scope':{'value':'unrestricted',
          'source_url':'https://example.org/call','snippet':'We support projects on any topic.'}})
    result=score_match(org(project={'activities':['specialized astronomy outreach']}),grant)
    topic=next(c for c in result.components if c.name=='topic')
    assert topic.score==0.5
    assert 'compatibility' in topic.explanation
    assert not result.off_topic


def test_unrestricted_marker_needs_evidence_and_does_not_override_specialist_title():
    invalid=opportunity(title='Small community ideas', summary='Creative ideas.',
        field_provenance={'purpose_scope':{'value':'unrestricted'}})
    result=score_match(org(project={'activities':['specialized astronomy outreach']}),invalid)
    assert next(c for c in result.components if c.name=='topic').score !=0.5
    contradictory=opportunity(title='Family Planning Services',
        field_provenance={'purpose_scope':{'value':'unrestricted',
         'source_url':'https://example.org/call','snippet':'Any topic.'}})
    assert score_match(org(),contradictory).off_topic


@pytest.mark.parametrize("route", ["between_rounds_members_only", "closed_between_rounds", "discontinued", "not_accepting_applications", "not_yet_open"])
def test_explicit_current_unavailability_is_blocked(route):
    result=score_match(org(),opportunity(route=route))
    assert any(label=="Application route" for label,_ in result.failed)


def test_invitation_and_exception_routes_remain_uncertain():
    for route in ("invitation_only", "main_round_closed_exceptional_off_cycle_possible"):
        result=score_match(org(),opportunity(route=route))
        assert any(label=="Application route" for label,_ in result.unknown)
        assert not any(label=="Application route" for label,_ in result.failed)
