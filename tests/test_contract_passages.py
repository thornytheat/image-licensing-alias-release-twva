from tests.fixtures_local import CatalogCase
from dataclasses import replace
from image_licensing.contracts import Rejected
from image_licensing.contract_passages.service import index_image_license_term, retrieve_image_license_terms
from image_licensing.asset_clearance.service import visible_image_license_terms


class TestRetrieval(CatalogCase):

    def gathered(self, **license_changes):
        plan = self.parse_license_query(**license_changes)
        return retrieve_image_license_terms(plan, self.license_edition, visible_image_license_terms(self.license_edition, plan)[0]).license_matches

    def test_query_returns_candidates_with_recall_channels(self):
        license_matches = self.gathered()
        self.assertTrue(license_matches)
        self.assertTrue(all(license_option.license_channels for license_option in license_matches))

    def test_permuting_visible_records_keeps_same_order(self):
        # TRAP-53: Result order must be invariant to source batch order.
        plan = self.parse_license_query()
        license_visible = visible_image_license_terms(self.license_edition, plan)[0]
        normal = retrieve_image_license_terms(plan, self.license_edition, license_visible)
        permuted = retrieve_image_license_terms(plan, self.license_edition, license_visible[::-1])
        self.assertEqual([(license_match.key, license_match.license_score) for license_match in normal.license_matches], [(license_match.key, license_match.license_score) for license_match in permuted.license_matches])

    def test_index_drops_invalid_index_fields_but_keeps_other_terms(self):
        source = self.first | {'image_license_term_terms': ['Abert', None, 13], 'text': 'Abert'}
        self.assertEqual(index_image_license_term(source)['abert'], 2)

    def test_out_of_catalog_supply_source_is_rejected(self):
        with self.assertRaises(Rejected) as fault:
            self.gathered(options={'affiliated_archive_filter': ['not-on-register']})
        self.assertEqual(fault.exception.code, 'unregistered-license-origin')

    def test_invalid_recall_capacity_cannot_silently_hide_candidates(self):
        instructions = self.parse_license_query()
        invalid = replace(self.license_edition, license_rules=self.license_edition.license_rules | {'recall_limit': 0})
        with self.assertRaises(Rejected):
            retrieve_image_license_terms(instructions, invalid, visible_image_license_terms(self.license_edition, instructions)[0])

    def test_query_with_no_hits_has_no_arbitrary_fallback_candidate(self):
        self.assertFalse(self.gathered(license_query_value='cobaltbramble'))

    def test_asset_references_cannot_match_a_different_collection_item(self):
        self.assertFalse(self.gathered(license_query_value='archive reproduction asset-other'))
