"""Evidence-backed purpose checks. Free-text absence never proves exclusion.

field_provenance['purpose_requirements'] is an all_of/any_of tree. Leaves
supply field, operator, values, source_url and quote. Explicit aliases require
individual source evidence. These checks establish project fit, not legal
applicant eligibility or source authenticity.
"""
from dataclasses import dataclass, field
import re
import unicodedata
from urllib.parse import urlparse
from .models import Opportunity, Org


@dataclass
class PurposeAssessment:
    status: str
    reasons: list[str] = field(default_factory=list)
    evidence: list[dict] = field(default_factory=list)


FIELDS = {'project.activities', 'project.outcomes', 'project.scale'}
SCALES = {'local', 'regional', 'national', 'international'}


def _normalized(value):
    value = unicodedata.normalize('NFKD', value.casefold())
    return re.sub(r'[^a-z0-9]+', ' ', value.encode('ascii', 'ignore').decode()).strip()


def _evidence(node):
    url, quote = node.get('source_url'), node.get('quote')
    try:
        parsed = urlparse(url) if isinstance(url, str) else None
    except ValueError:
        return None
    if not parsed or parsed.scheme not in {'http', 'https'} or not parsed.netloc:
        return None
    if not isinstance(quote, str) or not quote.strip():
        return None
    return {'source_url': url, 'quote': quote.strip()}


def _labels(value):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        return None
    result = {_normalized(v) for v in value if v.strip()}
    return result or None


def _leaf(org, node):
    evidence = _evidence(node)
    if evidence is None:
        return PurposeAssessment('unknown', ['Purpose clause lacks a source URL and supporting excerpt.'])
    path = node.get('field')
    if path not in FIELDS:
        return PurposeAssessment('unknown', ['Purpose clause uses an unsupported field.'], [evidence])
    actual = _labels(org.project.get(path.split('.')[1]))
    expected = _labels(node.get('values'))
    if actual is None or expected is None:
        return PurposeAssessment('unknown', [f'{path} or required purpose labels are not supplied.'], [evidence])
    aliases = node.get('aliases', [])
    for alias in aliases if isinstance(aliases, list) else []:
        if not isinstance(alias, dict) or _evidence(alias) is None:
            continue
        value, canonical = alias.get('value'), alias.get('as')
        if isinstance(value, str) and isinstance(canonical, str):
            if _normalized(value) in actual and _normalized(canonical) in expected:
                actual.add(_normalized(canonical))
    operator = node.get('operator')
    overlap = actual & expected
    label = node.get('label') if isinstance(node.get('label'), str) else path
    if operator in {'any', 'equals'} and overlap:
        return PurposeAssessment('supported', [f'{label} has an explicitly supported purpose value.'], [evidence])
    if operator == 'all' and expected <= actual:
        return PurposeAssessment('supported', [f'{label} establishes all required purpose values.'], [evidence])
    if operator == 'none' and overlap:
        return PurposeAssessment('contradicted', [f'{label} includes an explicitly excluded activity or outcome.'], [evidence])
    if path == 'project.scale' and operator in {'any', 'equals'}:
        if len(actual) == 1 and actual <= SCALES and expected <= SCALES:
            return PurposeAssessment('contradicted', [f'{label} does not match required delivery scale.'], [evidence])
    if operator not in {'any', 'all', 'none', 'equals'}:
        return PurposeAssessment('unknown', [f'{label} uses an unsupported purpose operator.'], [evidence])
    return PurposeAssessment('unknown', [f'{label} has not established required purpose; absence of matching words is not an exclusion.'], [evidence])


def evaluate_purpose(org: Org, opp: Opportunity) -> PurposeAssessment:
    specification = opp.field_provenance.get('purpose_requirements')
    if specification is None:
        return PurposeAssessment('unstated')
    visited = 0

    def visit(node, depth=0):
        nonlocal visited
        visited += 1
        if depth > 8 or visited > 100 or not isinstance(node, dict):
            return PurposeAssessment('unknown', ['Purpose specification is malformed or too complex.'])
        groups = [key for key in ('all_of', 'any_of') if key in node]
        if not groups:
            return _leaf(org, node)
        if len(groups) != 1 or 'field' in node:
            return PurposeAssessment('unknown', ['Purpose specification mixes incompatible rule forms.'])
        children = node[groups[0]]
        if not isinstance(children, list) or not children:
            return PurposeAssessment('unknown', ['Purpose group has no usable clauses.'])
        results = [visit(child, depth + 1) for child in children]
        statuses = [r.status for r in results]
        if groups[0] == 'all_of':
            status = ('contradicted' if 'contradicted' in statuses else
                      'supported' if all(s == 'supported' for s in statuses) else 'unknown')
        else:
            status = ('supported' if 'supported' in statuses else
                      'contradicted' if all(s == 'contradicted' for s in statuses) else 'unknown')
        return PurposeAssessment(status,
            [reason for result in results for reason in result.reasons],
            [item for result in results for item in result.evidence])
    return visit(specification)
