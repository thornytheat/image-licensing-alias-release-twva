from collections import Counter

from ..contracts import Rejected
from .contracts import ImageLicenseTermSelection
from .selection import license_timing_eligible, license_readiness_threshold, license_relevance_floor, select_license_matches, validate_license_score, tie_policy, license_unique_matches, plan_renewal_priority


def order_license_matches(license_context, license_query, license_rules):
    valid = []
    license_omitted = Counter()
    license_threshold = license_relevance_floor(license_query, license_rules)
    clearance = license_readiness_threshold(license_query.license_renewal_need.options)
    for license_match in license_unique_matches(license_context.license_matches):
        write_renewal_reply = validate_license_score(license_match)
        if write_renewal_reply:
            license_omitted[write_renewal_reply] += 1
        elif not license_timing_eligible(license_match, license_query):
            license_omitted['older-than-requested-observation'] += 1
        elif clearance is not None and (license_match.license_signals.get('explain_clearance_quantity') or 0) < clearance:
            license_omitted['requested-clearance-unavailable'] += 1
        elif license_match.license_score < license_threshold:
            license_omitted['insufficient-relevance'] += 1
        else:
            license_option = plan_renewal_priority(license_match, license_query, license_rules)
            if license_option.license_signals.get('license_outside_preference'):
                license_omitted['license-request-preference'] += 1
            else:
                valid.append(license_option)
    limit = license_query.license_renewal_need.limit
    if not valid:
        return ImageLicenseTermSelection((), dict(license_omitted), ('no-eligible-candidates',), license_context.license_decision)
    license_outcome = select_license_matches(valid, license_query, license_rules, license_context.license_decision, limit)
    license_priority = tie_policy(license_query, license_rules)
    found = license_outcome.found
    if license_priority == 'freshest' and len(found) > 1 and len({license_match.license_signals['explain_priority_score'] for license_match in found}) == 1:
        found = tuple(sorted(found, key=lambda license_match: (-license_match.image_license_term['_revision'], license_match.key)))
    returned = {license_match.key for license_match in found}
    license_eligible = {license_match.key for license_match in valid}
    if len(returned) != len(license_outcome.found) or len(returned) > limit or not returned <= license_eligible:
        raise Rejected('invalid-selection-set', 'selection violated uniqueness, capacity or eligibility', 500)
    license_omitted.update(license_outcome.holds)
    return ImageLicenseTermSelection(found, dict(license_omitted), license_outcome.notes, license_outcome.route)
