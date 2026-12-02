from tests.fixtures_local import CatalogCase
from image_licensing.contracts import Rejected
from image_licensing.renewal_questions.service import review_explain_dictionary
from image_licensing.renewal_questions.formulation import lex


class TestQueryIntake(CatalogCase):

    def test_query_normalizes_to_search_terms(self):
        packet = self.parse_license_query()
        self.assertIn('archive', packet.license_terms)
        self.assertEqual(packet.license_area, 'photographs')

    def test_request_limits_reject_boolean_values(self):
        with self.assertRaises(Rejected) as fault:
            self.parse_license_query(limit=True)
        self.assertEqual(fault.exception.code, 'invalid-integer')

    def test_area_scope_is_validated(self):
        with self.assertRaises(Rejected) as fault:
            self.parse_license_query(options={'collection': 'outside-registry'})
        self.assertIn(fault.exception.code, ('unknown-area', 'conflicting-area'))

    def test_measurement_request_contract(self):
        packet = self.parse_license_query(options={'license_renewal_need': {'duration_months': 10}})
        self.assertEqual(packet.license_constraints, {'duration_months': 10.0})
        with self.assertRaises(Rejected):
            self.parse_license_query(options={'license_renewal_need': {'unpublished_dimension': 10}})

    def test_offsets_point_back_to_original_input(self):
        # TRAP-45: Unicode normalization may change glyphs without moving the original span.
        raw = '🔥 Ｂirch cáfe ﬁttings'
        parsed = lex(raw)
        self.assertEqual(parsed[0].text, 'birch')
        self.assertEqual(raw[parsed[0].start:parsed[0].end], 'Ｂirch')
        self.assertEqual(parsed[-1].text, 'fittings')

    def test_numeric_identifier_cannot_be_normalized_away(self):
        with self.assertRaises(Rejected) as fault:
            review_explain_dictionary(self.license_edition.license_rules | {'license_renewal_need_aliases': {'case 110': 'case'}})
        self.assertEqual(fault.exception.code, 'protected-model-code')

    def test_followup_without_prior_does_not_search_other_docs(self):
        license_renewal_need = self.parse_license_query(license_query_value='and that license')
        self.assertEqual(license_renewal_need.license_terms, ())
        self.assertTrue(license_renewal_need.followup)
        self.assertEqual(license_renewal_need.write_renewal_reply, 'expired-or-missing-context')
