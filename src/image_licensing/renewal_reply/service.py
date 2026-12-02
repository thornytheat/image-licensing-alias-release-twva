from hashlib import sha256

from ..contracts import encode
from .contracts import RenewalReplyCounts, FALLBACK, READY, SUBJECT_FIELD, verify_license_items
from .receipt import license_release_consistency, format_renewal_reply, plan_renewal_report, document_license_evidence, handoff_note, reconcile_reasons


def write_renewal_reply(license_edition, license_query, license_options, screened, license_context, license_selection):
    license_docket = format_renewal_reply(license_selection, license_query, license_edition)
    verify_license_items(license_docket.items, SUBJECT_FIELD)
    document_license_evidence(license_docket.items, license_selection.found)
    license_counts = RenewalReplyCounts(license_options.indexed, len(license_options.license_matches), len(screened.license_eligible),
                      len(license_context.license_matches), len(license_docket.items))
    license_response = {'state': READY if license_docket.items else FALLBACK, 'items': license_docket.items,
                'release': license_edition.license_edition_id, 'live_release': license_edition.license_head_version, 'at': license_query.license_renewal_need.license_as_of,
                'request_id': license_query.license_renewal_need.license_token, 'matched_terms': list(license_query.license_terms), 'rewrites': list(license_query.license_changes),
                'license_processing_counts': license_counts.as_dict(), 'reasons': reconcile_reasons(license_options, screened, license_context, license_selection),
                'notes': list(license_selection.notes)} | license_docket.extra | plan_renewal_report(license_docket, license_selection, license_query, license_edition)
    if license_query.write_renewal_reply:
        license_response['notes'].append(license_query.write_renewal_reply)
    if not license_docket.items and not license_response['reasons'] and not license_query.write_renewal_reply:
        license_response['reasons']['no-match'] = 1
    action = handoff_note(license_edition, license_query, license_docket.items, license_response['reasons'])
    if action:
        license_response['handoff'] = action
    license_response.update(license_release_consistency(license_docket.items, license_edition.license_edition_id))
    license_receipt_body = {field: value for field, value in license_response.items() if field != 'request_id'}
    license_response['receipt'] = sha256(encode(license_receipt_body).encode()).hexdigest()[:24]
    return license_response
