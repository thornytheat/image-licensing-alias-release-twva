from tempfile import TemporaryDirectory
import json
from pathlib import Path
from unittest import TestCase

from image_licensing.contracts import ImageLicenseTermReader, LicenseRenewalNeed
from image_licensing.portal import ImageLicenseTermDesk
from image_licensing.renewal_questions.service import parse_license_query

SAMPLE = Path(__file__).resolve().parents[1] / 'sample_data' / 'field_catalog.json'


class CatalogCase(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'catalog.state'
        self.portal = ImageLicenseTermDesk(self.path)
        self.sample = json.loads(SAMPLE.read_text(encoding='utf-8'))
        self.request = self.sample['request']
        self.license_as_of = self.request['at']
        self.reader = ImageLicenseTermReader('default-reader', ('public',))
        self.portal.seed(SAMPLE)
        self.license_edition = self.portal.license_registry.license_snapshot()
        self.first = self.sample['initial']['upsert'][0]

    def license_request_body(self, **license_changes):
        original = dict(self.request)
        for external, internal in (('query', 'license_query_value'), ('at', 'license_as_of'), ('revision', 'license_edition_id')):
            if internal in license_changes:
                license_changes[external] = license_changes.pop(internal)
        if 'options' in license_changes:
            license_changes['options'] = original['options'] | license_changes['options']
        return original | license_changes

    def parse_license_query(self, **license_changes):
        return parse_license_query(LicenseRenewalNeed.from_body(self.license_request_body(**license_changes), self.reader), self.license_edition.license_rules)

    def perform(self, **license_changes):
        return self.portal.search(self.license_request_body(**license_changes), self.reader)

    def amend_license(self, license_edition_id=1, **license_changes):
        if 'license_rules' in license_changes:
            license_changes['settings'] = license_changes.pop('license_rules')
        return self.portal.license_registry.publish({'base': license_edition_id, 'operation_id': f'change-{license_edition_id}'} | license_changes)

    def license_record(self, license_position=0):
        key = self.sample['initial']['upsert'][license_position]['id']
        return next(image_license_term for image_license_term in self.license_edition.image_license_term_records if image_license_term['id'] == key)
