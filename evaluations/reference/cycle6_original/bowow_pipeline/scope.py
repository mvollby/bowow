"""Conservative geographic scope from explicit source clauses.

An embassy's name or a country mentioned in background is insufficient.
Only direct applicant, project-location or audience-location statements become
rules. Unresolved geographic names stay unknown for review.
"""
from __future__ import annotations

import html
import re

from .models import Opportunity

# Country vocabulary, not funder-specific eligibility logic.
COUNTRY_CODES = {
    'united states': 'US', 'united states of america': 'US', 'usa': 'US',
    'canada': 'CA', 'colombia': 'CO', 'kenya': 'KE', 'libya': 'LY',
    'tunisia': 'TN', 'spain': 'ES', 'andorra': 'AD', 'cabo verde': 'CV',
    'cape verde': 'CV', 'united kingdom': 'GB', 'greece': 'GR',
    'mexico': 'MX', 'brazil': 'BR', 'peru': 'PE', 'ecuador': 'EC',
    'argentina': 'AR', 'chile': 'CL', 'uganda': 'UG', 'tanzania': 'TZ',
    'south africa': 'ZA', 'nigeria': 'NG', 'ghana': 'GH', 'india': 'IN',
    'pakistan': 'PK', 'bangladesh': 'BD', 'nepal': 'NP', 'japan': 'JP',
    'germany': 'DE', 'france': 'FR', 'australia': 'AU',
}
COUNTRY_CODES.update({code.casefold(): code for code in COUNTRY_CODES.values()})

_SCOPE = r'(?P<scope>[A-Za-z][A-Za-z, \-]{1,150})'
PATTERNS = (
    ('project.beneficiary_countries', 'Audience geography', re.compile(
        r'\b(?:audiences?|beneficiaries|participants)\s+(?:within|in)\s+' + _SCOPE,
        re.IGNORECASE)),
    ('project.country', 'Project geography', re.compile(
        r'\b(?:projects?|programs?|activities|work)\s+(?:must\s+|shall\s+|will\s+)?'
        r'(?:be\s+)?(?:implemented|carried out|conducted|located|take place|operate)'
        r'\s+(?:primarily\s+)?(?:in|within)\s+' + _SCOPE,
        re.IGNORECASE)),
    ('country', 'Applicant geography', re.compile(
        r'\b(?:entities|organizations|applicants),?\s+(?:based in|from)\s+'
        r'(?P<scope>[^\n;:!?]{2,150}?),?\s+(?:are\s+)?eligible to apply',
        re.IGNORECASE)),
)


def _countries(scope: str) -> list[str] | None:
    pieces = re.split(r',|\s+(?:and|or)\s+', scope, flags=re.IGNORECASE)
    codes = []
    for piece in pieces:
        if not piece.strip():
            continue
        name = re.sub(r'^(?:(?:the|or|and)\s+)+', '', piece.strip(), flags=re.IGNORECASE)
        code = COUNTRY_CODES.get(name.casefold())
        if code is None:
            return None
        if code not in codes:
            codes.append(code)
    return codes or None


def inferred_scope(opp: Opportunity) -> tuple[list[dict], list[tuple[str, str]]]:
    """Return evidence-backed rules and ambiguous-scope review notes."""
    if not opp.source_url:
        return [], []
    text = html.unescape(' '.join([opp.eligibility_raw, opp.summary]))
    # Decode source formatting so quotes correspond to visible page text.
    text = re.sub(r'<[^>]*>', ' ', text)
    explicit = {rule.get('field') for rule in opp.requirements if isinstance(rule, dict)}
    rules, unknown = [], []
    seen = set()
    for field, label, pattern in PATTERNS:
        if field in explicit:
            continue
        for found in pattern.finditer(text):
            quote = found.group(0).strip()
            key = (field, quote)
            if key in seen:
                continue
            seen.add(key)
            before = text[max(0, found.start() - 25):found.start()].casefold()
            if re.search(r'\b(?:not|except|excluding|prohibit)\b[^.!?]*$', before):
                unknown.append((label, 'scope clause needs review because of preceding qualification: ' + quote))
                continue
            countries = _countries(found.group('scope'))
            if countries is None:
                first = re.sub(r'^(?:the|or|and)\s+', '', found.group('scope').strip(), flags=re.IGNORECASE)
                if not first or not first[0].isupper():
                    continue
                unknown.append((label, 'geographic scope could not be resolved: ' + quote))
                continue
            rules.append({'field': field, 'operator': 'in',
                          'value': countries, 'source_url': opp.source_url,
                          'quote': quote, 'label': label})
    return rules, unknown
