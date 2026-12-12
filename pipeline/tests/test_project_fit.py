from bowow_pipeline.project_fit import purpose_gap
from bowow_pipeline.models import Org, Opportunity
from bowow_pipeline.match import score_match


def test_family_planning_does_not_match_generic_literacy():
    org = Org('literacy', 'Adult Learning', 'US', '', 'Nonprofit', mission='Literacy and mentoring for adults')
    grant = Opportunity('test','family','Title X Family Planning Services Grants','Test',
                        summary='Health literacy and education', regions=['United States'],
                        applicant_types=['Nonprofit'], route='Open call', deadline='2027-12-01')
    match = score_match(org, grant)
    assert match.off_topic
    assert match.rating < 4.0
    assert not match.failed  # A project-purpose gap is not a legal exclusion.
    assert 'title evidence' in match.components[0].explanation


def test_specialist_profile_can_still_match():
    assert purpose_gap('Title X Family Planning Services Grants', 'We offer family planning and health literacy') is None
    assert purpose_gap('Reproductive Health', 'Ofrecemos servicios de salud reproductiva') is None


def test_research_and_sports_are_not_overgeneralized():
    assert purpose_gap('Biomedical research education', 'After-school tutoring')
    assert purpose_gap('Sports Visitor Program', 'Community art education')
    assert purpose_gap('Sports Visitor Program', 'Youth sports and tutoring') is None
    assert purpose_gap('Education and mentoring', 'Community tutoring') is None
