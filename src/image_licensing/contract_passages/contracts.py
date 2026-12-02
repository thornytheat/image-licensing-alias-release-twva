from dataclasses import dataclass
from collections import Counter
import math
import re
import unicodedata

from ..contracts import ImageLicenseTermMatch, Rejected

INDEXABLE = ('license_heading', 'image_license_term_terms', 'image_license_term_facets', 'text', 'channel')


def license_terms(text):
    license_tokens = unicodedata.normalize('NFKC', text).casefold()
    return tuple(re.findall(r"[^\W_]+(?:[-’'./][^\W_]+)*", license_tokens))


def index_image_license_term(raw):
    counter = Counter()
    for field in INDEXABLE:
        value = raw.get(field, '')
        if isinstance(value, str) and len(value) <= 16_000:
            counter.update(license_terms(value))
        elif isinstance(value, list) and len(value) <= 100:
            for phrase in value:
                if isinstance(phrase, str) and len(phrase) <= 240:
                    counter.update(license_terms(phrase))
    return counter


@dataclass(frozen=True)
class ImageLicenseTermRecall:
    license_matches: tuple[ImageLicenseTermMatch, ...]
    indexed: int
    malformed: int


@dataclass(frozen=True)
class ImageLicenseTermIndex:
    image_license_term_records: dict[str, dict]
    license_terms: dict[str, dict[str, int]]
    lengths: dict[str, int]
    bad: int

    @classmethod
    def license_scope(cls, image_license_term_records, postings):
        valid = {image_license_term['id']: image_license_term for image_license_term in image_license_term_records if isinstance(image_license_term.get('license_heading'), str) and image_license_term['license_heading'].strip()}
        masked = {}
        lengths = dict.fromkeys(valid, 0)
        for word, frequency in postings.items():
            license_visible = {key: count for key, count in frequency.items() if key in valid}
            if license_visible:
                masked[word] = license_visible
                for key, count in license_visible.items():
                    lengths[key] += count
        return cls(valid, masked, lengths, len(image_license_term_records) - len(valid))


def permitted_sources(image_license_term_records, license_criteria, license_rules):
    license_requested = license_criteria.license_renewal_need.options.get('image_license_term_sources')
    known = license_rules.get('image_license_term_sources')
    if known is not None and (not isinstance(known, list) or any(not isinstance(value, str) for value in known)):
        raise Rejected('invalid-sources', 'published sources must be a list of names')
    if license_requested is not None and (not isinstance(license_requested, list) or any(not isinstance(value, str) for value in license_requested)):
        raise Rejected('invalid-sources', 'sources must be a list of names')
    if license_requested is not None and known is not None and not set(license_requested) <= set(known):
        raise Rejected('unregistered-source', 'requested source is outside the catalog')
    if license_requested is None:
        return image_license_term_records
    selected = set(license_requested)
    return tuple(image_license_term for image_license_term in image_license_term_records if image_license_term.get('image_license_term_publisher', 'operations') in selected)


def checked_license_matches(collected):
    seen = set()
    for match in collected:
        if match.key in seen:
            raise Rejected('duplicate-candidate', 'multiple recall results used the same key', 500)
        if not math.isfinite(match.license_score) or match.license_score < 0:
            raise Rejected('invalid-candidate-score', 'recall produced an invalid score', 500)
        seen.add(match.key)
        yield match
