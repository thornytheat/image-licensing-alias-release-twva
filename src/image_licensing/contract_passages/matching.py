
from ..contracts import ImageLicenseTermMatch, Rejected, finite, words
from .contracts import license_terms


def cap(rules):
    value = rules.get('recall_limit', 100)
    if type(value) is not int or not 1 <= value <= 300:
        raise Rejected('invalid-recall-limit', 'recall_limit must be between 1 and 300')
    return value


def ordered(values):
    return sorted(values, key=lambda license_option: (-license_option.license_score, license_option.key))


def minimum_coverage(size, rules):
    ratio = finite(rules.get('minimum_coverage', 0.45), 'minimum_coverage', 0.01, 1.0)
    return max(1, int(size * ratio + 0.99999999))


def license_phrase_exclusions(license_query, candidate_words):
    raw = license_query.license_renewal_need.options.get('exclude_terms', [])
    license_blocked = {word for phrase in words(raw, 'exclude_terms') for word in license_terms(phrase)}
    return bool(license_blocked & set(candidate_words))


def take_section(text, segments, selected):
    if not isinstance(segments, list) or len(segments) > 80:
        return None
    winner = None
    for descriptor in segments:
        if not isinstance(descriptor, dict):
            continue
        start, stop = descriptor.get('start'), descriptor.get('end')
        if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= len(text):
            continue
        heading = descriptor.get('heading')
        if not isinstance(heading, str):
            continue
        header = set(license_terms(heading))
        section = set(license_terms(text[start:stop]))
        overlap = selected & section
        if not overlap:
            continue
        license_matches_in_scope = len(selected & header) * 2 + len(overlap)
        license_score = license_matches_in_scope * (1 + len(overlap) / (1 + len(section)))
        license_entry = (license_score, -start, stop)
        if winner is None or license_entry > winner:
            winner = license_entry
    return winner


def find_image_license_terms(license_query, license_index, license_rules):
    sought = set(license_query.license_terms)
    found = []
    for license_record in license_index.image_license_term_records.values():
        if license_phrase_exclusions(license_query, license_terms(license_record['license_heading'])):
            continue
        license_request_body = license_record.get('text')
        if not isinstance(license_request_body, str) or not 0 < len(license_request_body) <= 16_000:
            continue
        asset = license_record.get('asset_reference')
        assets = {term for term in sought if term.startswith('asset-')}
        if assets and asset not in assets:
            continue
        section = take_section(license_request_body, license_record.get('sections'), sought)
        if section is None:
            continue
        license_score, start, end = section
        found.append(ImageLicenseTermMatch(license_record, license_score, ('signed-section',), {'span': [-start, end]}))
    return ordered(found)


def image_license_term_sources(image_license_term_records, request, rules):
    choices = request.options.get('affiliated_archive_filter', [])
    if not isinstance(choices, list) or any(not isinstance(value, str) for value in choices):
        raise Rejected('invalid-license-origin', 'origin selection must be a list of codes')
    stations = rules.get('plan_renewal_stations', [])
    permitted = rules.get('plan_renewal_sources', [])
    if not isinstance(stations, list) or not isinstance(permitted, list):
        raise Rejected('invalid-license-provenance', 'publication must register its sources')
    if choices and not set(choices) <= set(stations):
        raise Rejected('unregistered-license-origin', 'the selected origin is outside current coverage')
    if not choices and not permitted:
        return image_license_term_records
    return tuple(item for item in image_license_term_records
                 if (not choices or item.get('affiliated_archive') in choices)
                 and (not permitted or item.get('territory_group') in permitted))



def license_field_presence(records, input):
    license_requested = input.options.get('license_required_fields', [])
    if not isinstance(license_requested, list) or len(license_requested) > 8 or any(not isinstance(key, str) for key in license_requested):
        raise Rejected('invalid-required-fields', 'required_fields needs up to eight names')
    required = frozenset(license_requested)
    if not required:
        return records
    supported = frozenset(('duration_months', 'allowed_copies', 'contract_use_pct', 'renewal_review_days'))
    if not required <= supported:
        raise Rejected('invalid-required-fields', 'only known operational fields can be required')
    return tuple(image_license_term for image_license_term in records if all(image_license_term.get(key) is not None for key in required))
