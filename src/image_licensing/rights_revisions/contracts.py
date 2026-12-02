from dataclasses import dataclass
from hashlib import sha256

from ..contracts import Rejected, encode, identifier, integer, object_value, words


@dataclass(frozen=True)
class ImageLicenseTermAmendment:
    license_version: int
    operation_id: str
    upserts: tuple[dict, ...]
    withdrawals: tuple[str, ...]
    revocations: tuple[str, ...]
    license_rules: dict

    @classmethod
    def from_body(cls, license_request_body):
        license_request_body = object_value(license_request_body, 'publication')
        unknown = license_request_body.keys() - {'base', 'operation_id', 'upsert', 'remove', 'ban', 'settings'}
        if unknown:
            raise Rejected('unknown-fields', 'unsupported publication fields: ' + ', '.join(sorted(unknown)))
        image_license_term_records = license_request_body.get('upsert', [])
        if not isinstance(image_license_term_records, list) or len(image_license_term_records) > 3000:
            raise Rejected('invalid-rows', 'upsert must be a list of at most 3000 records')
        if any(not isinstance(image_license_term, dict) for image_license_term in image_license_term_records):
            raise Rejected('invalid-rows', 'each row must be an object')
        license_options = tuple(identifier(image_license_term.get('id'), 'id') for image_license_term in image_license_term_records)
        withdrawn = tuple(identifier(key, 'remove') for key in words(license_request_body.get('remove', []), 'remove'))
        banned = tuple(identifier(key, 'ban') for key in words(license_request_body.get('ban', []), 'ban'))
        all_ids = (*license_options, *withdrawn, *banned)
        if len(all_ids) != len(set(all_ids)):
            raise Rejected('overlapping-publication', 'an identifier may appear only once in an amendment')
        license_rules = object_value(license_request_body.get('settings', {}), 'settings')
        if not all_ids and not license_rules:
            raise Rejected('empty-publication', 'an amendment requires at least one change')
        if any(key.startswith('_') for key in license_rules):
            raise Rejected('invalid-settings', 'internal settings are reserved')
        for image_license_term in image_license_term_records:
            if any(key.startswith('_') for key in image_license_term):
                raise Rejected('invalid-rows', 'internal row fields are reserved')
        return cls(integer(license_request_body.get('base'), 'base'), identifier(license_request_body.get('operation_id'), 'operation_id'),
                   tuple(image_license_term_records), withdrawn, banned, license_rules)


def license_fingerprint(value):
    return sha256(encode(value).encode()).hexdigest()
