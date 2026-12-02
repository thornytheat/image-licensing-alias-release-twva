from tests.fixtures_local import CatalogCase
from image_licensing.contracts import Rejected
from image_licensing.portal import ImageLicenseTermDesk


class TestReleaseLedger(CatalogCase):

    def test_publications_advance_and_retry_is_idempotent(self):
        options = {'settings': {'review_note': 'verified by steward'}}
        once = self.amend_license(**options)
        repeated = self.amend_license(**options)
        self.assertEqual(once, repeated)
        self.assertEqual(self.portal.license_registry.current_license(), 2)

    def test_operation_key_cannot_describe_two_amendments(self):
        self.amend_license(license_rules={'review_note': 'first'})
        with self.assertRaisesRegex(Rejected, r'[Oo]peration|identifier|token'):
            self.amend_license(license_rules={'review_note': 'changed'})

    def test_release_restores_previous_postings(self):
        # TRAP-54: A historical edition must pair records with its own index.
        key = self.first['id']
        cue = 'backdated-phrase'
        self.amend_license(upsert=[self.first | {'image_license_term_terms': [cue]}])
        self.assertIn(key, self.portal.license_registry.license_snapshot().postings[cue])
        self.assertNotIn(cue, self.portal.license_registry.license_snapshot(1).postings)
        restore = self.portal.license_registry.rollback({'base': 2, 'to': 1, 'operation_id': 'restore-postings'})
        self.assertEqual(restore['revision'], 3)
        self.assertNotIn(cue, self.portal.license_registry.license_snapshot().postings)

    def test_permanent_withdrawal_survives_rollback(self):
        key = self.first['id']
        self.amend_license(ban=[key])
        self.portal.license_registry.rollback({'base': 2, 'to': 1, 'operation_id': 'restore-others'})
        self.assertNotIn(key, {image_license_term['id'] for image_license_term in self.portal.license_registry.license_snapshot().image_license_term_records})
        self.assertNotIn(key, {image_license_term['id'] for image_license_term in self.portal.license_registry.license_snapshot(1).image_license_term_records})

    def test_two_writers_cannot_both_advance_same_base(self):
        from concurrent.futures import ThreadPoolExecutor

        def write(name):
            try:
                return self.amend_license(operation_id=name, license_rules={'revision_writer': name})['revision']
            except Rejected as error:
                return error.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            license_observed = set(pool.map(write, ('publisher-a', 'publisher-b')))
        self.assertEqual(license_observed, {2, 'stale-base'})

    def test_new_process_recovers_same_release_data(self):
        self.amend_license(license_rules={'verified': True})
        license_window = ImageLicenseTermDesk(self.path).license_registry.license_snapshot()
        self.assertEqual(license_window.license_edition_id, 2)
        self.assertIs(license_window.license_rules['verified'], True)

    def test_bad_amendment_rolls_back_atomically(self):
        item = self.first | {'image_license_term_terms': ['removed marker']}
        with self.assertRaises(Rejected):
            self.amend_license(upsert=[item], license_rules={'license_renewal_need_aliases': {'part 420': 'no-model'}})
        self.assertEqual(self.portal.license_registry.current_license(), 1)
        self.assertNotIn('removed', self.portal.license_registry.license_snapshot().postings)
