from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

from ..contracts import Rejected
from .contracts import RenewalReply, SUBJECT_FIELD


def title_row(item):
    return {SUBJECT_FIELD: item.key, 'license_heading': item.image_license_term['license_heading'], 'row_version': item.image_license_term['_revision'],
            'recall_channels': list(item.license_channels), 'order_score': item.license_signals['explain_priority_score']}


def cash(value):
    return str(Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def reconcile_reasons(license_options, screened, license_context, license_selection):
    license_rejections = Counter(screened.license_rejections)
    license_rejections.update(license_context.held)
    license_rejections.update(license_selection.holds)
    if license_options.malformed:
        license_rejections['unindexable-label'] += license_options.malformed
    return dict(sorted(license_rejections.items()))


def license_proof_marker(license_match):
    return { 'context': license_match.license_signals['explain_observation_mode'], 'checks': list(license_match.license_signals.get('checks', ())) }


def handoff_note(license_edition, license_query, items, license_rejections):
    messages = license_edition.license_rules.get('explain_handoff_directory', {})
    if not isinstance(messages, dict):
        raise Rejected('invalid-handoff-rules', 'handoff_messages must be an object')
    if items:
        return None
    action = None
    if license_query.write_renewal_reply in messages:
        action = messages[license_query.write_renewal_reply]
    else:
        for code, _ in Counter(license_rejections).most_common():
            if code in messages:
                action = messages[code]
                break
    if action is None:
        action = messages.get('default')
    if action is None:
        return None
    if not isinstance(action, dict) or set(action) != {'team', 'action'} or any(
        not isinstance(value, str) or not 0 < len(value) < 200 for value in action.values()
    ):
        raise Rejected('invalid-handoff-rules', 'a handoff requires a team and action')
    return action


def format_renewal_reply(license_selection, license_query, license_edition):
    transcript = []
    proof = []
    for license_match in license_selection.found:
        license_record = license_match.license_signals['citation']
        authority = license_edition.authority.get(license_record['id'], {})
        if authority.get('_revision') != license_record['row_version']:
            continue
        start, stop = license_record['span']
        cited = license_record['quote']
        if authority['text'][start:stop] != cited:
            continue
        transcript.append(title_row(license_match) | {'agreement': license_record['agreement'], 'permitted_use': license_record['usage'],
                                            'territory': license_record['territory'], 'renewal_deadline': license_record['renewal_until'],
                                            'citation': license_record})
        proof.append(license_record)
    earliest = min((term['renewal_until'] for term in proof), default=None)
    shared_scope = proof[0]['agreement'] if proof else None
    return RenewalReply(transcript, {'answer': '\n'.join(item['quote'] for item in proof) if proof else None,
                               'agreement': shared_scope, 'review_before': earliest,
                               'citations': proof, 'focus': ' '.join(license_query.license_terms) if proof else None})


def document_license_evidence(records, selected):
    decisions = {license_match.key: license_match for license_match in selected}
    for item in records:
        handle = item[SUBJECT_FIELD]
        license_verified = decisions.get(handle)
        if license_verified is None:
            raise Rejected('unknown-license-decision', 'a receipt refers to a record outside the selected set', 500)
        lineage = license_verified.license_signals.get('image_license_term_evidence', [])
        value = license_verified.license_signals.get('monthly_copy_allowance')
        if value is None:
            continue
        license_version = license_verified.license_signals['explain_rules_release']
        item['license_context'] = {
            'monthly_copy_allowance': value, 'unit': license_verified.license_signals['explain_measure_unit'],
            'rules_revision': license_version, 'source_observations': lineage,
        }


def plan_renewal_report(license_docket, license_selection, license_query, license_edition):
    selected = {license_match.key: license_match for license_match in license_selection.found}
    holdings = {}
    for item in license_docket.items:
        contract = selected[item[SUBJECT_FIELD]]
        citation = contract.license_signals['citation']
        key = citation['asset']
        rights = holdings.setdefault(key, {'agreement': citation['agreement'], 'licensed_actions': []})
        rights['licensed_actions'].append(citation['usage'])
    return {'rights_by_asset': holdings, 'request_collection': license_query.license_area,
            'renewal_record_sufficient': bool(holdings), 'written_review_required': not holdings}



def license_release_consistency(items, license_edition_id):
    superseded = []
    for item in items:
        updated = item['row_version']
        if updated > license_edition_id:
            raise Rejected('future-receipt-row', 'a result cannot refer to a row from a future publication', 500)
        if updated < license_edition_id:
            superseded.append(item[SUBJECT_FIELD])
    return {'unchanged_license_keys': sorted(superseded), 'last_rule_release': license_edition_id}
