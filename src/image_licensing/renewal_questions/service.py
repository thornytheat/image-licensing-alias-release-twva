from ..contracts import Rejected
from .contracts import LicenseRenewalNeedQuery, allow_required_terms, read_license_renewal_need, review_areas, start
from .formulation import apply, dictionary


def review_explain_dictionary(license_rules):
    dictionary(license_rules)
    review_areas(license_rules)
    allow_required_terms(frozenset(), license_rules)


def parse_license_query(license_renewal_need, license_rules):
    license_draft, required = start(license_renewal_need, license_rules)
    apply(license_draft, license_renewal_need, license_rules)
    allowed = review_areas(license_rules)
    allow_required_terms(required, license_rules)
    if license_draft.license_area and allowed and license_draft.license_area not in allowed:
        raise Rejected('unknown-area', f'{license_draft.license_area} is outside published coverage')
    if not license_draft.license_terms and not license_draft.write_renewal_reply:
        raise Rejected('empty-terms', 'query contains no searchable terms')
    unique_terms = tuple(dict.fromkeys(license_draft.license_terms))
    if len(unique_terms) > 48:
        raise Rejected('too-many-terms', 'at most 48 distinct search terms are allowed')
    return LicenseRenewalNeedQuery(license_renewal_need, unique_terms, license_draft.license_area, license_draft.license_minimum, required,
                       tuple(license_draft.license_changes), license_draft.endpoints, license_draft.followup, license_draft.write_renewal_reply, read_license_renewal_need(license_renewal_need.options))
