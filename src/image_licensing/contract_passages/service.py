from .contracts import ImageLicenseTermRecall, ImageLicenseTermIndex, checked_license_matches, index_image_license_term as index_image_license_term, permitted_sources
from .matching import license_field_presence, cap, find_image_license_terms, image_license_term_sources


def retrieve_image_license_terms(license_criteria, license_edition, visible_image_license_terms):
    license_scope = permitted_sources(visible_image_license_terms, license_criteria, license_edition.license_rules)
    license_options = image_license_term_sources(license_scope, license_criteria.license_renewal_need, license_edition.license_rules)
    license_index = ImageLicenseTermIndex.license_scope(license_field_presence(license_options, license_criteria.license_renewal_need), license_edition.postings)
    if license_criteria.write_renewal_reply:
        return ImageLicenseTermRecall((), len(license_index.image_license_term_records), license_index.bad)
    license_options = find_image_license_terms(license_criteria, license_index, license_edition.license_rules)
    license_verified = tuple(checked_license_matches(license_options))
    return ImageLicenseTermRecall(license_verified[:cap(license_edition.license_rules)], len(license_index.image_license_term_records), license_index.bad)
