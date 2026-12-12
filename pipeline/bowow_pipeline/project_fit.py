"""Conservative project-purpose checks backed by an opportunity's title.

These identify missing evidence of fit, not legal applicant ineligibility.
A precise specialist purpose must also appear in the organization's profile
before generic education/mentoring terms can support a strong topic score.
"""
import re
import unicodedata


def normalized(text: str) -> str:
    text = unicodedata.normalize('NFKD', text.casefold())
    return re.sub(r'[^a-z0-9]+', ' ', text.encode('ascii', 'ignore').decode()).strip()


PURPOSES = (
    ('biomedical research',
     ('biomedical', 'genomics', 'genomic', 'biospecimen', 'clinical trial',
      'cancer research', 'biomedical specimen', 'hiv aids research',
      'specimen collections', 'human genome', 'biomedical research'),
     ('biomedical', 'genomic', 'biospecimen', 'clinical research',
      'cancer research', 'investigacion biomedica')),
    ('family planning services',
     ('family planning', 'reproductive health'),
     ('family planning', 'reproductive health', 'sexual health',
      'planificacion familiar', 'salud reproductiva')),
    ('advanced computing infrastructure',
     ('advanced cyberinfrastructure',),
     ('cyberinfrastructure', 'high performance computing', 'research computing',
      'computational infrastructure')),
    ('sports exchange',
     ('sports visitor', 'sports exchange', 'sports diplomacy'),
     ('sport', 'sports', 'athletics', 'deporte', 'deportes')),
)


def purpose_gap(title: str, organization_text: str) -> str | None:
    title_text = ' ' + normalized(title) + ' '
    profile = ' ' + normalized(organization_text) + ' '
    for purpose, title_phrases, profile_phrases in PURPOSES:
        if any(' ' + phrase + ' ' in title_text for phrase in title_phrases):
            if not any(' ' + phrase + ' ' in profile for phrase in profile_phrases):
                return (f'the title specifies {purpose}, but the organization profile '
                        f'does not describe that work; title evidence: {title}')
    return None
