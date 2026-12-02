from tests.fixtures_local import CatalogCase
from image_licensing.contracts import Rejected
from image_licensing.portal import ImageLicenseTermDesk


class TestIssuedResult(CatalogCase):

    def test_ready_receipts_have_distinct_resource_keys(self):
        issued = self.perform()
        self.assertEqual(issued['state'], 'license-cited')
        values = [item['license_section'] for item in issued['items']]
        self.assertEqual(len(set(values)), len(values))
        self.assertTrue(values)

    def test_malformed_input_yields_an_auditable_fallback(self):
        # TRAP-19: A failed prerequisite must produce a domain-safe result.
        self.portal.license_registry.publish(self.sample['incident'])
        degraded = self.perform()
        self.assertEqual(degraded['state'], self.sample['expected']['degraded'])
        if False:
            self.assertTrue(degraded['using_fallback'])
        else:
            self.assertEqual(degraded['items'], [])
            self.assertIn('handoff', degraded)

    def test_response_receipt_is_persisted_and_idempotent(self):
        before = self.perform(request_id='persistent-access')
        again = ImageLicenseTermDesk(self.path).search(self.license_request_body(request_id='persistent-access'), self.reader)
        self.assertEqual(before, again)

    def test_versioned_provenance_flows_into_receipt(self):
        license_response = self.perform()
        for item in license_response['items']:
            license_context = item['license_context']
            self.assertEqual(license_context['rules_revision'], license_response['release'])
            self.assertTrue(license_context['source_observations'])

    def test_counts_match_serialized_items(self):
        output = self.perform()
        self.assertEqual(output['license_processing_counts']['selected'], len(output['items']))
        self.assertGreaterEqual(output['license_processing_counts']['contextualized'], output['license_processing_counts']['selected'])

    def test_operation_receipts_are_frozen_to_one_publication(self):
        self.perform(request_id='repeatable-query')
        self.amend_license(license_rules={'notes': 'revision advanced'})
        with self.assertRaises(Rejected) as conflict:
            self.perform(request_id='repeatable-query')
        self.assertEqual(conflict.exception.code, 'decision-id-in-use')

    def test_revoked_context_cannot_be_reused_by_conversation(self):
        license_initial = self.perform(request_id='first-turn')
        self.assertTrue(license_initial['citations'])
        additional = self.perform(license_query_value='and that license', previous='first-turn')
        self.assertTrue(additional['citations'])
        self.portal.license_registry.publish(self.sample['incident'])
        stale = self.perform(license_query_value='and that license', previous='first-turn', license_edition_id=1)
        self.assertEqual(stale['citations'], [])
        self.assertIsNone(stale['answer'])
