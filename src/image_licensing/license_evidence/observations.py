
from ..contracts import Rejected, finite, identifier, integer
from .contracts import ImageLicenseTermHold


def setting_int(license_rules, key, default, maximum=4_102_444_800):
    return integer(license_rules.get(key, default), key, maximum=maximum)


def with_license_facts(license_match, value, marker, **values):
    return license_match.enrich(explain_observed_value=value, explain_observation_mode=marker, **values)


def time_value(image_license_term, key):
    return integer(image_license_term.get(key), key)


def verify_license_provenance(license_match, license_edition, license_query):
    origin = license_match.image_license_term.get('explain_published_signal')
    if origin is None and license_edition.license_rules.get('require_provenance') is not True:
        return None, None
    if not isinstance(origin, dict):
        return None, 'signal-provenance-missing'
    source = identifier(origin.get('publisher'), 'signal publisher')
    channels = license_edition.license_rules.get('explain_signal_publishers', [])
    if not isinstance(channels, list) or any(not isinstance(value, str) for value in channels):
        raise Rejected('invalid-signal-sources', 'allowed signal publishers must be a list')
    if channels and source not in channels:
        return None, 'signal-publisher-untrusted'
    time = integer(origin.get('recorded_at'), 'signal recorded time')
    if time > license_query.license_renewal_need.license_as_of:
        return None, 'signal-provenance-from-future'
    license_version = integer(origin.get('batch'), 'signal batch', license_minimum=1)
    return {'publisher': source, 'observed_at': time, 'batch': license_version, 'release': license_edition.license_edition_id}, None


def renewal_period(image_license_term, license_as_of):
    signed = time_value(image_license_term, 'recorded_at')
    begins = time_value(image_license_term, 'renewal_from')
    ends = time_value(image_license_term, 'renewal_until')
    if not signed <= license_as_of or not begins <= license_as_of < ends:
        return None
    return begins, ends


def explain_feature(license_match, license_query, license_edition, license_routing):
    clause = license_match.image_license_term
    period = renewal_period(clause, license_query.license_renewal_need.license_as_of)
    if period is None:
        return ImageLicenseTermHold('renewal-period-inactive')
    offset, end = license_match.license_signals['span']
    license_request_body = clause['text']
    if not 0 <= offset < end <= len(license_request_body) or end - offset > 720:
        return ImageLicenseTermHold('unusable-contract-offsets')
    license_quotation = license_request_body[offset:end]
    usage = identifier(clause.get('permitted_use'), 'permitted_use')
    region = identifier(clause.get('territory'), 'territory')
    ask = license_query.license_renewal_need.options.get('territory', region)
    if ask != region:
        return ImageLicenseTermHold('territory-excluded')
    qualification = clause.get('answer_key')
    if not isinstance(qualification, str) or not qualification or qualification.casefold() not in license_quotation.casefold():
        return ImageLicenseTermHold('unsigned-renewal-proposition')
    license_edition_id = integer(clause.get('edition'), 'edition', license_minimum=1)
    statement = {'id': license_match.key, 'row_version': clause['_revision'], 'edition': license_edition_id, 'span': [offset, end],
                 'quote': license_quotation, 'agreement': clause['agreement'], 'usage': usage, 'territory': region,
                 'renewal_from': period[0], 'renewal_until': period[1], 'asset': clause.get('asset_reference')}
    return with_license_facts(license_match, 1 / max(1, period[1] - license_query.license_renewal_need.license_as_of), 'effective-renewal-term',
                    citation=statement, qualification=qualification)


def calculate_print_scope(image_license_term, license_requested):
    first = finite(image_license_term.get('duration_months'), 'duration_months', 0, 36.0)
    second = finite(image_license_term.get('allowed_copies'), 'allowed_copies', 0, 60000.0)
    third = finite(image_license_term.get('contract_use_pct'), 'contract_use_pct', 0, 100.0)
    fourth = finite(image_license_term.get('renewal_review_days'), 'renewal_review_days', 0, 90.0)
    if min(first, second, third, fourth) < 0:
        raise Rejected('negative-operational-reading', 'operational readings must be nonnegative')
    license_observed = second / max(1, first)
    return round(license_observed * third / 100, 4)


def bind_explain_observation(license_match, license_criteria, license_edition):
    capture_field = 'plan_renewal_updated_at'
    batch_field = 'plan_renewal_batch'
    now = license_criteria.license_renewal_need.license_as_of
    image_license_term_records = license_match.image_license_term.get('segments') or [license_match.image_license_term]
    values = []
    provenance = set()
    for license_record in image_license_term_records:
        if capture_field not in license_record:
            continue
        license_recorded = integer(license_record[capture_field], capture_field)
        if license_recorded > now:
            continue
        batch = identifier(license_record.get(batch_field), batch_field)
        values.append(calculate_print_scope(license_record, license_criteria.license_constraints))
        provenance.add((license_record['_revision'], batch, license_recorded))
    if not values:
        return license_match.enrich(monthly_copy_allowance=None, image_license_term_evidence=[])
    metric = values[0]
    certified = [{'release': license_number, 'batch': lot, 'as_of': license_clock} for license_number, lot, license_clock in sorted(provenance)]
    return license_match.enrich(monthly_copy_allowance=round(metric, 3), image_license_term_evidence=certified,
                      explain_measure_unit='copies/month', explain_rules_release=license_edition.license_edition_id)



def license_observation_window(license_match, license_edition, license_renewal_need):
    age_label = 'plan_renewal_max_age_seconds'
    maximum = license_edition.license_rules.get(age_label)
    if maximum is None:
        return True
    allowed_age = integer(maximum, age_label, 0, 604800)
    stamp_field = 'plan_renewal_updated_at'
    batches = license_match.image_license_term.get('segments') or [license_match.image_license_term]
    for license_entry in batches:
        value = license_entry.get(stamp_field)
        if type(value) is not int or not 0 <= license_renewal_need.license_as_of - value <= allowed_age:
            return False
    return True
