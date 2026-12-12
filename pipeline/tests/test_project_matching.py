from bowow_pipeline.models import Opportunity, Org
from bowow_pipeline.match import score_match


def opportunity(**changes):
    values = dict(source='test',native_id='project',title='Community garden restoration',
                  funder_name='Example',summary='Native habitat restoration and environmental education',
                  applicant_types=['Nonprofit'],regions=['Colombia'],currency='USD',
                  amount_max=5000,route='Rolling')
    values.update(changes)
    return Opportunity(**values)


def test_project_country_is_not_applicant_country():
    org = Org('sample','Example','US','','Nonprofit',
              project={'country':'CO','activities':['native habitat restoration'],
                       'requested_amount':4000,'currency':'USD'})
    grant=opportunity(requirements=[{'field':'project.country','operator':'in','value':['CO'],
                                    'source_url':'https://example.org/call','quote':'Projects must operate in Colombia.'}])
    result=score_match(org,grant)
    assert not any(label=='Geography' for label,_ in result.failed)
    assert any('project.country' in label for label in result.passed)


def test_project_currency_and_request_limit():
    org=Org('sample','Example','CO','','Nonprofit',project={'requested_amount':7000,'currency':'USD'})
    assert any(label=='Requested amount' for label,_ in score_match(org,opportunity()).failed)
    org.project['currency']='CAD'
    result=score_match(org,opportunity())
    assert any(label=='Requested amount' for label,_ in result.unknown)
    assert not any(label=='Requested amount' for label,_ in result.failed)


def test_actual_project_overrides_broad_mission_for_topic():
    org=Org('sample','Research University','US','','Nonprofit',mission='Clinical cancer research',
            project={'summary':'Provide adult literacy tutoring','activities':['tutoring']})
    grant=opportunity(title='Cancer research educational training',summary='Biomedical research mentoring',regions=['United States'])
    assert score_match(org,grant).off_topic


def test_partial_locality_list_never_establishes_exclusion():
    org=Org('sample','Example','US','','Nonprofit',project={'county':'Clark'})
    grant=opportunity(requirements=[{
        'field':'project.county','operator':'in','value':['Pierce'],
        'exhaustive':False,'source_url':'https://example.org/call',
        'quote':'We also consider communities in southwest Washington.'}])
    result=score_match(org,grant)
    assert not any('project.county' in label for label,_ in result.failed)
    assert any('project.county' in label for label,_ in result.unknown)


def test_verified_rolling_intake_does_not_invent_a_deadline():
    org=Org('sample','Example','CO','','Nonprofit')
    grant=opportunity(field_provenance={'intake':{
        'status':'verified_rolling','source_url':'https://example.org/call',
        'snippet':'We accept requests year-round.'}})
    result=score_match(org,grant)
    assert grant.deadline is None
    assert not any(label=='Deadline' for label,_ in result.unknown)
    assert any('verified rolling' in label for label in result.passed)
