from collections import defaultdict

from .contracts import ImageLicenseTermEdition, ImageLicenseTermReader, LicenseRenewalNeed, Rejected
from .contract_passages.service import index_image_license_term, retrieve_image_license_terms
from .renewal_questions.service import parse_license_query

TRIAL_READER = ImageLicenseTermReader()


def trial_edition(license_rules, records):
    postings = defaultdict(dict)
    for record in records:
        for term, count in index_image_license_term(record).items():
            postings[term][record['id']] = count
    return ImageLicenseTermEdition(0, 0, license_rules, records, dict(postings), {}, {})


def trial_recall(license_rules, records, text):
    license_renewal_need = LicenseRenewalNeed(text, 0, TRIAL_READER, 'alias-trial', 30, {})
    license_query = parse_license_query(license_renewal_need, license_rules)
    recall = retrieve_image_license_terms(license_query, trial_edition(license_rules, records), records)
    return sorted(license_match.key for license_match in recall.license_matches)


def chapter_records(chapter):
    return tuple(chapter['records'][key] for key in sorted(chapter['records']))


def describe_alias_revision(prior_chapter, new_chapter):
    before_map = prior_chapter['rules'].get('license_renewal_need_aliases', {})
    after_map = new_chapter['rules'].get('license_renewal_need_aliases', {})
    if not isinstance(before_map, dict) or not isinstance(after_map, dict) or before_map == after_map:
        return {}
    prior_records = chapter_records(prior_chapter)
    new_records = chapter_records(new_chapter)
    prior_by_id = {record['id']: record for record in prior_records}
    entries = []
    for alias in sorted(set(before_map) | set(after_map)):
        before, after = before_map.get(alias), after_map.get(alias)
        if before == after:
            continue
        found_before = trial_recall(prior_chapter['rules'], prior_records, alias)
        finds_now = trial_recall(new_chapter['rules'], new_records, alias)
        protected = []
        for work in found_before:
            asset = prior_by_id[work].get('asset_reference')
            if not isinstance(asset, str) or not asset.strip():
                continue
            probe = f'{alias} {asset}'
            if len(probe) > 400:
                continue
            kept_before = trial_recall(prior_chapter['rules'], prior_records, probe)
            kept_after = trial_recall(new_chapter['rules'], new_records, probe)
            missing = [key for key in kept_before if key not in kept_after]
            if missing:
                raise Rejected('alias-trial-failed',
                               f'work-number query "{probe}" would lose citations for: ' + ', '.join(missing))
            protected.extend(key for key in kept_before if key not in protected)
        entries.append({
            'alias': alias,
            'before': before,
            'after': after,
            'applies_to': 'short-name-queries',
            'short_name_found_before': found_before,
            'short_name_now_finds': finds_now,
            'work_number_queries': 'citations-kept',
            'protected_works': protected,
            'other_queries': 'unchanged',
        })
    if not entries:
        return {}
    return {'alias_revision': {'changed_aliases': entries, 'work_number_rule': 'work-number-priority'}}
