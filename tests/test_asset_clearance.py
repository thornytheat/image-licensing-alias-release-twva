from tests.fixtures_local import CatalogCase
from image_licensing.asset_clearance.conditions import check_license_eligibility


class TestEligibility(CatalogCase):

    def evaluate_license(self, license_record=None, **license_changes):
        return check_license_eligibility(self.license_record() if license_record is None else license_record, self.parse_license_query(**license_changes), self.license_edition.license_rules)

    def test_effective_window_uses_exclusive_end(self):
        end = self.license_record()['image_license_term_live_until']
        self.assertEqual(self.evaluate_license(license_as_of=end).code, 'outside-effective-window')

    def test_missing_operational_state_never_defaults_open(self):
        broken = dict(self.license_record())
        del broken['licence_state']
        self.assertEqual(self.evaluate_license(broken).code, 'malformed-state')

    def test_malformed_dates_are_masked_independently(self):
        # TRAP-44: The broken record cannot poison or pass the eligible set.
        license_match = self.license_record() | {'image_license_term_live_from': 'late'}
        self.assertEqual(self.evaluate_license(license_match).code, 'malformed-integer')
        self.assertTrue(self.evaluate_license().usable)

    def test_unexpected_area_does_not_pass(self):
        notice = self.license_record() | {'area': 'unserved'}
        self.assertEqual(self.evaluate_license(notice).code, 'out-of-area')

    def test_operator_hold_expires_at_upper_boundary(self):
        license_active = {'code': 'close-for-review', 'from': self.license_as_of-1, 'until': self.license_as_of+50}
        item = self.license_record() | {'image_license_term_holds': [license_active]}
        self.assertEqual(self.evaluate_license(item).code, 'operator-hold')
        self.assertTrue(self.evaluate_license(item, license_as_of=self.license_as_of+50).usable)

    def test_missing_required_clearance_is_visible_as_a_hold(self):
        license_query_value = self.parse_license_query()
        rule = self.license_edition.license_rules | {'clearance_version': 8}
        self.assertEqual(check_license_eligibility(self.license_record(), license_query_value, rule).code, 'clearance-version-unavailable')

    def test_domain_operational_rule(self):
        self.assertEqual(self.evaluate_license(self.license_record(), options={'purpose': 'broadcast'}).code, 'licence-purpose-excluded')
