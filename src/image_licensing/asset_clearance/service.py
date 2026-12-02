from collections import Counter

from .contracts import ImageLicenseTermScreening
from .conditions import check_license_eligibility , can_read as can_read


def visible_image_license_terms(license_edition, license_query):
    return tuple(image_license_term for image_license_term in license_edition.image_license_term_records if can_read(image_license_term, license_edition.authority, license_query, license_edition.live_settings)), {}


def review_license_match(license_match, license_query, license_rules):
    return check_license_eligibility(license_match.image_license_term, license_query, license_rules)


def screen_image_license_terms(license_matches, license_query, license_rules):
    license_rejections = Counter()
    license_eligible_pool = []
    for license_match in license_matches:
        license_verdict = review_license_match(license_match, license_query, license_rules)
        if license_verdict.usable:
            license_eligible_pool.append(license_match.enrich(explain_clearance_quantity=license_verdict.quantity, checks=license_verdict.details))
        else:
            license_rejections[license_verdict.code] += 1
    return ImageLicenseTermScreening(tuple(license_eligible_pool), dict(license_rejections))


def license_eligibility_summary(license_result):
    return {'eligible': len(license_result.license_eligible), 'excluded': sum(license_result.license_rejections.values()),
            'reason_codes': tuple(sorted(license_result.license_rejections))}
