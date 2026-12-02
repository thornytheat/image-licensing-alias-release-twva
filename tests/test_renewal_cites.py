from tests.fixtures_local import CatalogCase
from image_licensing.contracts import ImageLicenseTermMatch
from image_licensing.contract_passages.service import retrieve_image_license_terms
from image_licensing.asset_clearance.service import screen_image_license_terms, visible_image_license_terms
from image_licensing.license_evidence.service import context_for_image_license_terms
from image_licensing.renewal_cites.service import order_license_matches
from image_licensing.license_evidence.contracts import ImageLicenseTermContext


class TestLiveSelection(CatalogCase):

    def ordered(self, **license_changes):
        instructions = self.parse_license_query(**license_changes)
        license_visible = visible_image_license_terms(self.license_edition, instructions)[0]
        license_matches = retrieve_image_license_terms(instructions, self.license_edition, license_visible)
        license_eligible = screen_image_license_terms(license_matches.license_matches, instructions, self.license_edition.license_rules)
        quoted = context_for_image_license_terms(license_eligible.license_eligible, instructions, self.license_edition, None)
        return order_license_matches(quoted, instructions, self.license_edition.license_rules)

    def test_default_order_is_nonempty_and_unique(self):
        selected = self.ordered()
        self.assertTrue(selected.found)
        self.assertEqual(len(selected.found), len({license_match.key for license_match in selected.found}))

    def test_irrelevant_numeric_outlier_does_not_propagate(self):
        # TRAP-32: Invalid floating-point scores cannot enter ordering or JSON.
        license_matches = ImageLicenseTermContext((ImageLicenseTermMatch(self.license_record(), float('nan')),), {})
        license_outcome = order_license_matches(license_matches, self.parse_license_query(), self.license_edition.license_rules)
        self.assertFalse(license_outcome.found)
        self.assertEqual(license_outcome.holds['invalid-relevance'], 1)

    def test_empty_candidates_preserve_route_metadata(self):
        state = ImageLicenseTermContext((), {}, {'variant': 'control'})
        license_result = order_license_matches(state, self.parse_license_query(), self.license_edition.license_rules)
        self.assertEqual(license_result.route, {'variant': 'control'})
        self.assertFalse(license_result.found)

    def test_request_floor_can_disqualify_results(self):
        state = self.ordered(options={'minimum_relevance': 100_000})
        self.assertFalse(state.found)
        self.assertIn('insufficient-relevance', state.holds)

    def test_output_order_is_stable_across_identical_requests(self):
        original = self.ordered()
        another = self.ordered()
        self.assertEqual([license_match.key for license_match in original.found], [license_match.key for license_match in another.found])

    def test_selected_items_are_traceable_to_scored_candidates(self):
        selected = self.ordered()
        for license_result in selected.found:
            self.assertIsInstance(license_result.license_signals['explain_priority_score'], float)
            self.assertGreater(license_result.image_license_term['_revision'], 0)

    def test_preference_changes_actual_business_selection(self):
        license_chosen = self.ordered(options={'agreement': 'unknown-contract'})
        self.assertFalse(license_chosen.found)
