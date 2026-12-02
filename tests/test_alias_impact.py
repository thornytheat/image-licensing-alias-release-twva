from tests.fixtures_local import CatalogCase
from image_licensing.contracts import Rejected

OLD_TEXT = '  Moonlight series renewal is granted for six months from written approval.'
NEW_TEXT = '  Sunrise concerto renewal is granted for six months from written approval.'
RENAMED_TEXT = '  Twilight series renewal is granted for six months from written approval.'


class TestAliasRevisionImpact(CatalogCase):
    def setUp(self):
        super().setUp()
        self.aliases = dict(self.sample['initial']['settings']['license_renewal_need_aliases'])
        self.old_work = self.first | {
            'id': 'old-work',
            'asset_reference': 'asset-old',
            'license_heading': 'Moonlight Series · 旧件续期',
            'image_license_term_terms': ['moonlight', 'series renewal'],
            'image_license_term_facets': ['moonlight'],
            'text': OLD_TEXT,
            'sections': [{'start': 2, 'end': len(OLD_TEXT), 'heading': 'moonlight'}],
        }
        self.new_work = self.old_work | {
            'id': 'new-work',
            'asset_reference': 'asset-new',
            'license_heading': 'Sunrise Concerto · 新件续期',
            'image_license_term_terms': ['sunrise concerto'],
            'image_license_term_facets': ['sunrise concerto'],
            'text': NEW_TEXT,
            'sections': [{'start': 2, 'end': len(NEW_TEXT), 'heading': 'sunrise concerto'}],
        }

    def alias_amendment(self, **overrides):
        body = {
            'base': 2,
            'operation_id': 'alias-moonlight',
            'settings': {'license_renewal_need_aliases': self.aliases | {'moonlight': 'sunrise concerto'}},
            'upsert': [self.new_work],
        }
        return body | overrides

    def sections_of(self, reply):
        return [item['license_section'] for item in reply['items']]

    def test_publish_result_explains_which_queries_the_alias_revision_applies_to(self):
        base = self.amend_license(upsert=[self.old_work])
        self.assertNotIn('alias_revision', base)
        result = self.portal.license_registry.publish(self.alias_amendment())
        self.assertEqual(result['revision'], 3)
        self.assertEqual(result['alias_revision']['work_number_rule'], 'work-number-priority')
        [entry] = result['alias_revision']['changed_aliases']
        self.assertEqual(entry['alias'], 'moonlight')
        self.assertIsNone(entry['before'])
        self.assertEqual(entry['after'], 'sunrise concerto')
        self.assertEqual(entry['applies_to'], 'short-name-queries')
        self.assertEqual(entry['short_name_found_before'], ['old-work'])
        self.assertEqual(entry['short_name_now_finds'], ['new-work'])
        self.assertEqual(entry['work_number_queries'], 'citations-kept')
        self.assertEqual(entry['protected_works'], ['old-work'])
        self.assertEqual(entry['other_queries'], 'unchanged')

    def test_formal_queries_follow_the_published_ruling(self):
        self.amend_license(upsert=[self.old_work])
        before = self.perform(license_query_value='moonlight')
        self.assertEqual(self.sections_of(before), ['old-work'])
        self.portal.license_registry.publish(self.alias_amendment())
        short_name = self.perform(license_query_value='moonlight')
        self.assertEqual(short_name['state'], 'license-cited')
        self.assertEqual(self.sections_of(short_name), ['new-work'])
        numbered = self.perform(license_query_value='moonlight asset-old')
        self.assertEqual(self.sections_of(numbered), ['old-work'])
        self.assertIn('work-number-priority', {change['rule'] for change in numbered['rewrites']})
        canonical = self.perform(license_query_value='sunrise concerto')
        self.assertEqual(self.sections_of(canonical), ['new-work'])
        pinned = self.perform(license_query_value='moonlight', license_edition_id=2)
        self.assertEqual(self.sections_of(pinned), ['old-work'])

    def test_retry_of_the_same_amendment_applies_only_once(self):
        self.amend_license(upsert=[self.old_work])
        once = self.portal.license_registry.publish(self.alias_amendment())
        twice = self.portal.license_registry.publish(self.alias_amendment())
        self.assertEqual(once, twice)
        self.assertEqual(once['alias_revision'], twice['alias_revision'])
        self.assertEqual(self.portal.license_registry.current_license(), 3)

    def test_failed_trial_keeps_the_previous_release_for_formal_answers(self):
        self.amend_license(upsert=[self.old_work])
        renamed = self.old_work | {
            'license_heading': 'Twilight Series · 改名旧件',
            'image_license_term_terms': ['twilight'],
            'image_license_term_facets': ['twilight'],
            'text': RENAMED_TEXT,
            'sections': [{'start': 2, 'end': len(RENAMED_TEXT), 'heading': 'twilight'}],
        }
        body = self.alias_amendment(upsert=[renamed, self.new_work])
        with self.assertRaises(Rejected) as fault:
            self.portal.license_registry.publish(body)
        self.assertEqual(fault.exception.code, 'alias-trial-failed')
        self.assertEqual(self.portal.license_registry.current_license(), 2)
        formal = self.perform(license_query_value='moonlight')
        self.assertEqual(formal['state'], 'license-cited')
        self.assertEqual(self.sections_of(formal), ['old-work'])
        self.assertEqual(formal['release'], 2)
