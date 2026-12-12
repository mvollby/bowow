"""Evaluate explicit funder rules against a project and applicant context.

Rules require a source URL and a verbatim excerpt. This evaluates saved
research, not source authenticity or legal eligibility certification.
Missing evidence, profile values and comparable currencies remain unknown.
"""
from __future__ import annotations

import math
import re
from datetime import date
from urllib.parse import urlparse

from .models import Opportunity, Org

PROJECT_FIELDS = {
    'summary', 'outcomes', 'scale', 'country', 'region', 'county', 'municipality', 'locality',
    'activities', 'beneficiaries', 'beneficiary_countries', 'requested_amount',
    'total_budget', 'currency', 'costs', 'start', 'end', 'duration_months',
    'cofunding_amount', 'cofunding_currency', 'partners',
}
APPLICANT_FIELDS = {
    'legal_status', 'public_charity_status', 'legal_years', 'paid_staff',
    'annual_expenses', 'annual_income', 'average_annual_income_3years', 'currency',
    'memberships', 'invited', 'nominated', 'unrelated_board_members', 'external_audit_budgeted',
}
NUMERIC_FIELDS = {
    'requested_amount', 'total_budget', 'duration_months', 'cofunding_amount',
    'legal_years', 'paid_staff', 'annual_expenses', 'annual_income', 'average_annual_income_3years', 'unrelated_board_members',
}
MONEY_FIELDS = {'project.requested_amount', 'project.total_budget',
                'project.cofunding_amount', 'applicant_details.annual_expenses',
                'applicant_details.annual_income', 'applicant_details.average_annual_income_3years'}
LIST_FIELDS = {'activities', 'outcomes', 'beneficiaries', 'beneficiary_countries', 'partners', 'memberships'}
STRING_FIELDS = {
    'legal_status', 'public_charity_status', 'summary', 'scale', 'country', 'region',
    'county', 'municipality', 'locality', 'currency', 'cofunding_currency',
    'start', 'end',
}


def validate_context(value: object, section: str) -> str:
    """Return an API validation error, or an empty string."""
    if not isinstance(value, dict):
        return f'{section} must be an object'
    allowed = PROJECT_FIELDS if section == 'project' else APPLICANT_FIELDS
    if set(value) - allowed:
        return f'{section} has unsupported fields: {", ".join(sorted(set(value) - allowed))}'
    for key, item in value.items():
        if item is None:
            continue
        if key in NUMERIC_FIELDS:
            if isinstance(item, bool) or not isinstance(item, (float, int)) or not math.isfinite(item) or item < 0:
                return f'{section}.{key} must be a finite nonnegative number'
        elif key == 'beneficiaries' and isinstance(item, str):
            continue
        elif key in LIST_FIELDS:
            if not isinstance(item, list) or not all(isinstance(s, str) for s in item):
                return f'{section}.{key} must be a list of strings'
        elif key in STRING_FIELDS:
            if not isinstance(item, str):
                return f'{section}.{key} must be text'
            if key == 'scale' and item not in {'', 'local', 'regional', 'national', 'international'}:
                return f'{section}.scale must be local, regional, national or international'
            if key in {'currency', 'cofunding_currency'} and item and not re.fullmatch('[A-Z]{3}', item):
                return f'{section}.{key} must be a three-letter uppercase currency code'
            if key == 'country' and item and not re.fullmatch('[A-Z]{2}', item):
                return f'{section}.country must be a two-letter uppercase country code'
            if key in {'start', 'end'} and item:
                try:
                    date.fromisoformat(item)
                except ValueError:
                    return f'{section}.{key} must be an ISO date'
        elif key in {'invited', 'nominated', 'external_audit_budgeted'}:
            if not isinstance(item, bool):
                return f'{section}.{key} must be true or false'
        elif key == 'costs':
            if not isinstance(item, list):
                return 'project.costs must be a list'
            for cost in item:
                if not isinstance(cost, dict) or set(cost) - {'category', 'amount'} or not isinstance(cost.get('category'), str):
                    return 'project.costs entries need category and optional amount'
                amount = cost.get('amount')
                if amount is not None and (isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(amount) or amount < 0):
                    return 'project.costs amounts must be finite nonnegative numbers'
    if section == 'project':
        start, end = value.get('start'), value.get('end')
        if start and end and start > end:
            return 'project.end must be on or after project.start'
        requested, total = value.get('requested_amount'), value.get('total_budget')
        if requested is not None and total is not None and requested > total:
            return 'project.requested_amount cannot exceed total_budget'
    return ''


def _value(org: Org, path: str):
    if path in {'country', 'applicant_type', 'name'}:
        return getattr(org, path) or None
    parts = path.split('.')
    if len(parts) != 2 or parts[0] not in {'project', 'applicant_details'}:
        return None
    allowed = PROJECT_FIELDS if parts[0] == 'project' else APPLICANT_FIELDS
    if parts[1] not in allowed:
        return None
    value = getattr(org, parts[0]).get(parts[1])
    if parts[1] == 'costs' and isinstance(value, list):
        return [row['category'] for row in value if isinstance(row, dict) and 'category' in row]
    return value


def _canonical(value):
    return value.casefold().strip() if isinstance(value, str) else value


def _compare(actual, operator: str, expected) -> bool | None:
    if operator in {'min', 'max'}:
        if isinstance(actual, bool) or isinstance(expected, bool):
            return None
        if not isinstance(actual, (int, float)) or not isinstance(expected, (int, float)):
            return None
        if not math.isfinite(actual) or not math.isfinite(expected):
            return None
        return actual >= expected if operator == 'min' else actual <= expected
    if operator in {'before', 'after'}:
        try:
            a, b = date.fromisoformat(actual), date.fromisoformat(expected)
        except (ValueError, TypeError):
            return None
        return a <= b if operator == 'before' else a >= b
    if operator == 'equals':
        return _canonical(actual) == _canonical(expected)
    if not isinstance(expected, list):
        return None
    values = actual if isinstance(actual, list) else [actual]
    if any(isinstance(v, (dict, list)) for v in values + expected):
        return None
    found = {_canonical(v) for v in values}
    wanted = {_canonical(v) for v in expected}
    if operator in {'in', 'any'}:
        return bool(found & wanted)
    if operator in {'not_in', 'none'}:
        return not bool(found & wanted)
    if operator == 'all':
        return wanted <= found
    return None


def evaluate_requirements(org: Org, opp: Opportunity) -> tuple[list, list, list]:
    """Return passed labels and failed/unknown (label, explanation) tuples."""
    passed, failed, unknown = [], [], []
    for rule in opp.requirements:
        if not isinstance(rule, dict):
            unknown.append(('Project requirement', 'requirement is not a structured rule'))
            continue
        path = rule.get('field', '')
        label = rule.get('label') or path or 'Project requirement'
        if not isinstance(path, str) or not isinstance(label, str) or not isinstance(rule.get('operator'), str) or rule.get('value') is None:
            unknown.append(('Project requirement', 'requirement has malformed field, operator or value'))
            continue
        quote = rule.get('quote')
        url = rule.get('source_url', '')
        try:
            parsed = urlparse(url) if isinstance(url, str) else None
            source_present = parsed and parsed.scheme in {'http', 'https'} and parsed.netloc
        except ValueError:
            source_present = False
        if not source_present or not isinstance(quote, str) or not quote.strip():
            unknown.append((label, 'requirement lacks source URL or supporting excerpt'))
            continue
        actual = _value(org, path)
        if actual is None or actual == '':
            unknown.append((label, f'{path} is not provided'))
            continue
        if path in MONEY_FIELDS:
            section, name = path.split('.')
            context = getattr(org, section)
            key = 'cofunding_currency' if name == 'cofunding_amount' else 'currency'
            if not context.get(key) or not rule.get('currency') or context[key] != rule['currency']:
                unknown.append((label, 'currency is missing or differs; no conversion assumed'))
                continue
        verdict = _compare(actual, rule.get('operator', ''), rule.get('value'))
        detail = f'{path} {rule.get("operator")} {rule.get("value")}; evidence: {quote} ({url})'
        if verdict is False and rule.get('operator') in {'in', 'any', 'equals'} and rule.get('exhaustive') is False:
            unknown.append((label, 'the source country/locality list is partial; absence does not establish exclusion'))
            continue
        if verdict is None:
            unknown.append((label, 'unsupported or incomparable requirement: ' + detail))
        elif verdict:
            passed.append(label)
        else:
            failed.append((label, detail))
    return passed, failed, unknown
