from ..contracts import Rejected, finite, identifier, integer, words
from .contracts import ImageLicenseTermClearance


def row_status(image_license_term, license_query):
    if image_license_term.get('licence_state') != 'open':
        return 'closed-record' if image_license_term.get('licence_state') in ('closed', 'paused', 'withdrawn') else 'malformed-state'
    license_begin = integer(image_license_term.get('image_license_term_live_from'), 'image_license_term_live_from')
    end = integer(image_license_term.get('image_license_term_live_until'), 'image_license_term_live_until')
    if license_begin >= end:
        return 'invalid-effective-window'
    if not license_begin <= license_query.license_renewal_need.license_as_of < end:
        return 'outside-effective-window'
    if image_license_term.get('area') != license_query.license_area and image_license_term.get('area') != '*':
        return 'out-of-area'
    if license_query.required:
        license_recorded = {value.casefold() for value in words(image_license_term.get('image_license_term_facets'), 'image_license_term_facets')}
        if not license_query.required <= license_recorded:
            return 'missing-requested-tag'
    flags = words(image_license_term.get('image_license_term_restrictions', []), 'image_license_term_restrictions')
    if 'suspended' in flags:
        return 'suspended-record'
    if 'administrative-hold' in flags:
        return 'administrative-hold'
    return None


def check_license_eligibility(image_license_term, license_query, license_rules):
    try:
        failure = row_status(image_license_term, license_query)
        if failure:
            return ImageLicenseTermClearance(failure)
        holds = review_holds(image_license_term, license_query, license_rules)
        if holds:
            return ImageLicenseTermClearance('operator-hold', details=holds)
        protection = clearance_record(image_license_term, license_query, license_rules)
        if protection:
            return ImageLicenseTermClearance(protection)
        license_constraints = inspect_license_requirements(image_license_term, license_query.license_constraints)
        if license_constraints:
            return ImageLicenseTermClearance('outside-license-measurements', details=license_constraints)
        return license_conditions(image_license_term, license_query, license_rules)
    except Rejected as error:
        return ImageLicenseTermClearance('malformed-' + error.code.removeprefix('invalid-'))


def request_flag(options, name):
    value = options.get(name, False)
    if type(value) is not bool:
        raise Rejected('invalid-boolean', f'{name} must be boolean')
    return value


def served_capacity(image_license_term, total_label, deduction_labels):
    stock = integer(image_license_term.get(total_label), total_label, maximum=100_000)
    deductions = tuple(integer(image_license_term.get(label, 0), label, maximum=100_000) for label in deduction_labels)
    if sum(deductions) > stock:
        return None
    return stock - sum(deductions)


def review_holds(image_license_term, license_query, license_rules):
    holds = image_license_term.get('image_license_term_holds', [])
    if not isinstance(holds, list) or len(holds) > 64:
        raise Rejected('invalid-review-holds', 'review_holds must list time-bounded holds')
    license_active = []
    for license_entry in holds:
        if not isinstance(license_entry, dict):
            raise Rejected('invalid-review-hold', 'review hold must be an object')
        start = integer(license_entry.get('from'), 'review hold start')
        until = integer(license_entry.get('until'), 'review hold end')
        if start >= until:
            raise Rejected('invalid-review-hold', 'invalid review hold interval')
        code = identifier(license_entry.get('code'), 'review hold code')
        scope = license_entry.get('audience', 'all')
        if scope not in ('all', 'public', 'operators'):
            raise Rejected('invalid-review-hold', 'unrecognized review hold audience')
        operator = license_query.license_renewal_need.actor.administrator
        applicable = scope == 'all' or (scope == 'operators' and operator) or (scope == 'public' and not operator)
        if applicable and start <= license_query.license_renewal_need.license_as_of < until:
            license_active.append(code)
    return tuple(sorted(set(license_active)))


def clearance_record(image_license_term, license_query, license_rules):
    wanted = license_rules.get('clearance_version')
    if wanted is None:
        return None
    required = integer(wanted, 'clearance_version', license_minimum=1, maximum=10_000)
    license_stamp = image_license_term.get('image_license_term_approval')
    if not isinstance(license_stamp, dict) or license_stamp.get('schema') != required:
        return 'clearance-version-unavailable'
    write_renewal_reply = integer(license_stamp.get('issued'), 'clearance issue time')
    expiry = integer(license_stamp.get('expires'), 'clearance expiry time')
    if not write_renewal_reply <= license_query.license_renewal_need.license_as_of < expiry:
        return 'clearance-expired'
    issuers = words(license_rules.get('clearance_issuers', []), 'clearance_issuers')
    if issuers and license_stamp.get('issuer') not in issuers:
        return 'clearance-issuer-unrecognized'
    return None


def license_conditions(image_license_term, license_query, license_rules):
    raw_text = image_license_term.get('text')
    if not isinstance(raw_text, str) or not raw_text.strip():
        return ImageLicenseTermClearance('document-body-unavailable')
    if image_license_term.get('signed') is not True:
        return ImageLicenseTermClearance('unsigned-licence')
    agreement = image_license_term.get('agreement')
    if not isinstance(agreement, str) or not agreement:
        return ImageLicenseTermClearance('missing-licence-reference')
    purpose = license_query.license_renewal_need.options.get('purpose', 'print')
    if not isinstance(purpose, str) or purpose not in words(image_license_term.get('purposes', []), 'purposes'):
        return ImageLicenseTermClearance('licence-purpose-excluded')
    if image_license_term.get('public_excerpt') is True and 'public' in license_query.license_renewal_need.actor.roles:
        return ImageLicenseTermClearance(details=('signed-public-excerpt',))
    if license_query.license_renewal_need.actor.subject not in words(image_license_term.get('counterparties', []), 'counterparties') and 'rights-desk' not in license_query.license_renewal_need.actor.roles:
        return ImageLicenseTermClearance('licence-party-excluded')
    return ImageLicenseTermClearance(details=('signed-private-excerpt',))


def can_read(image_license_term, authority, license_query, license_rules):
    current_license = authority.get(image_license_term['id'])
    return (current_license is not None and current_license['_revision'] == image_license_term['_revision'] and
            check_license_eligibility(current_license, license_query, license_rules).usable)


EDITION_MEASURES = {'duration_months': (36.0, 'min'), 'allowed_copies': (60000.0, 'min'), 'contract_use_pct': (100.0, 'min'), 'renewal_review_days': (90.0, 'max')}


def inspect_license_requirements(license_option, license_requirements):
    failed = []
    for field, bound in license_requirements.items():
        license_width, direction = EDITION_MEASURES[field]
        measured = finite(license_option.get(field), field, 0, license_width)
        if direction == 'min' and measured < bound:
            failed.append(field)
        if direction == 'max' and measured > bound:
            failed.append(field)
    return tuple(failed)
