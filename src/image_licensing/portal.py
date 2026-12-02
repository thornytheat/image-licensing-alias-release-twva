from dataclasses import replace
from pathlib import Path

from .contracts import LicenseRenewalNeed, decode, integer
from .alias_impact import describe_alias_revision
from .rights_revisions.service import ImageLicenseTermRegister
from .renewal_questions.service import parse_license_query, review_explain_dictionary
from .contract_passages.service import index_image_license_term, retrieve_image_license_terms
from .asset_clearance.service import screen_image_license_terms, visible_image_license_terms , can_read
from .license_evidence.service import context_for_image_license_terms 
from .renewal_cites.service import order_license_matches
from .renewal_reply.service import write_renewal_reply

TITLE = '影像授权续期规程问答'
PACKAGE = 'image_licensing'
LICENSE_LOOKUP = '/api/rights/answer'
LICENSE_EXPOSURE_ENABLED = False


class ImageLicenseTermDesk:
    def __init__(self, path):
        self.license_registry = ImageLicenseTermRegister(path, index_image_license_term, retire_image_license_term_withdrawals=True, validate=check_license_publication, describe=describe_alias_revision)

    def health(self):
        license_edition_id = self.license_registry.current_license()
        return {'service': PACKAGE, 'status': 'ready' if license_edition_id else 'waiting-for-catalog', 'release': license_edition_id}

    def seed(self, path):
        bundle = decode(Path(path).read_text(encoding='utf-8'))
        return self.license_registry.publish(bundle['initial'])

    def search(self, license_request_body, actor):
        license_renewal_need = LicenseRenewalNeed.from_body(license_request_body, actor)

        def evaluate_license(license_edition, traffic, prior_license_receipt):
            license_query = parse_license_query(license_renewal_need, license_edition.license_rules)
            if license_query.followup:
                license_context = timely_focus(prior_license_receipt, license_edition, license_query)
                if license_context:
                    license_query = parse_license_query(replace(license_renewal_need, prior_focus=license_context), license_edition.license_rules)
            license_visible, license_exclusions = visible_image_license_terms(license_edition, license_query)
            pool = retrieve_image_license_terms(license_query, license_edition, license_visible)
            license_eligible_pool = screen_image_license_terms(pool.license_matches, license_query, license_edition.license_rules)
            if license_exclusions:
                license_eligible_pool = replace(license_eligible_pool, license_rejections=license_eligible_pool.license_rejections | license_exclusions)
            contextual = context_for_image_license_terms(license_eligible_pool.license_eligible, license_query, license_edition, traffic)
            selected = order_license_matches(contextual, license_query, license_edition.license_rules)
            return write_renewal_reply(license_edition, license_query, pool, license_eligible_pool, contextual, selected)

        return self.license_registry.decide(license_renewal_need, license_request_body, evaluate_license)


def check_license_publication(license_rules):
    review_explain_dictionary(license_rules)


def timely_focus(turn, license_edition, license_query):
    if not turn or not turn.get('citations') or not turn.get('focus'):
        return ''
    ttl = integer(license_edition.license_rules.get('followup_ttl', 900), 'followup_ttl', 1, 86400)
    if not 0 <= license_query.license_renewal_need.license_as_of - turn['at'] <= ttl:
        return ''
    open_license_transaction = {image_license_term['id']: image_license_term for image_license_term in license_edition.image_license_term_records}
    for citation in turn['citations']:
        image_license_term = open_license_transaction.get(citation['id'])
        if image_license_term is None or image_license_term['_revision'] != citation['row_version'] or not can_read(image_license_term, license_edition.authority, license_query, license_edition.live_settings):
            return ''
        license_begin, end = citation['span']
        if image_license_term['text'][license_begin:end] != citation['quote']:
            return ''
    return turn['focus']
