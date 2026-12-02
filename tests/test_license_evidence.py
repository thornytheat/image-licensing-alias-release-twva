from tests.fixtures_local import CatalogCase
from dataclasses import replace
from image_licensing.contracts import ImageLicenseTermMatch, Rejected
from image_licensing.license_evidence.observations import explain_feature, verify_license_provenance, bind_explain_observation


class TestOperationalSignals(CatalogCase):

    def run_feature(self, image_license_term=None, license_signals=None, **options):
        original = self.license_record() if image_license_term is None else image_license_term
        return explain_feature(ImageLicenseTermMatch(original, 1.0, ('text',), license_signals or {}), self.parse_license_query(**options), self.license_edition,
                       {'variant': original.get('variant', 'control'), 'reason': 'assigned'})

    def test_invalid_source_clock_is_excluded(self):
        # TRAP-42: An arrival or observation after the request cannot affect serving.
        license_stamp = {'publisher': 'local-steward', 'recorded_at': self.license_as_of+1, 'batch': 2}
        item = ImageLicenseTermMatch(self.license_record() | {'explain_published_signal': license_stamp}, 1.0)
        license_record, license_blocked = verify_license_provenance(item, self.license_edition, self.parse_license_query())
        self.assertIsNone(license_record)
        self.assertEqual(license_blocked, 'signal-provenance-from-future')

    def test_future_business_reading_cannot_inflate_current_measurement(self):
        raw = self.license_record() | {'plan_renewal_updated_at': self.license_as_of + 50}
        license_selection = bind_explain_observation(ImageLicenseTermMatch(raw, 1.0), self.parse_license_query(), self.license_edition)
        self.assertIsNone(license_selection.license_signals['monthly_copy_allowance'])

    def test_operational_observation_binds_row_and_rule_versions(self):
        measured = bind_explain_observation(ImageLicenseTermMatch(self.license_record(), 1.0), self.parse_license_query(), self.license_edition)
        self.assertEqual(measured.license_signals['image_license_term_evidence'][0]['release'], 1)
        self.assertEqual(measured.license_signals['image_license_term_evidence'][0]['batch'], 'readings-1')
        self.assertIsNotNone(measured.license_signals['monthly_copy_allowance'])

    def test_optional_publisher_policy_fails_closed(self):
        policy = replace(self.license_edition, license_rules=self.license_edition.license_rules | {'require_provenance': True})
        _, license_reason = verify_license_provenance(ImageLicenseTermMatch(self.license_record(), 1.0), policy, self.parse_license_query())
        self.assertEqual(license_reason, 'signal-provenance-missing')

    def test_invalid_numeric_observation_is_rejected(self):
        malformed = self.license_record() | {'duration_months': 'broken units'}
        with self.assertRaises(Rejected):
            bind_explain_observation(ImageLicenseTermMatch(malformed, 1.0), self.parse_license_query(), self.license_edition)

    def test_expired_renewal_period_cannot_be_cited(self):
        license_result = self.run_feature(image_license_term=self.license_record() | {'renewal_until': self.license_as_of})
        self.assertEqual(license_result.code, 'renewal-period-inactive')
