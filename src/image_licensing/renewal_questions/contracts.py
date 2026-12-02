from dataclasses import dataclass, field

from ..contracts import LicenseRenewalNeed, Rejected, finite, words

AREA = 'collection'


@dataclass(frozen=True)
class Token:
    text: str
    start: int
    end: int


@dataclass(frozen=True)
class LicenseRenewalNeedQuery:
    license_renewal_need: LicenseRenewalNeed
    license_terms: tuple[str, ...]
    license_area: str
    license_minimum: float
    required: frozenset[str]
    license_changes: tuple[dict, ...] = ()
    endpoints: tuple[str, ...] = ()
    followup: bool = False
    write_renewal_reply: str | None = None
    license_constraints: dict[str, float] = field(default_factory=dict)


@dataclass
class LicenseRenewalNeedDraft:
    text: str
    license_area: str
    license_minimum: float
    license_terms: tuple[str, ...] = ()
    license_changes: list[dict] = field(default_factory=list)
    endpoints: tuple[str, ...] = ()
    followup: bool = False
    write_renewal_reply: str | None = None


def start(license_renewal_need, rules):
    license_chosen = license_renewal_need.options.get(AREA, rules.get('collection_default', ''))
    if not isinstance(license_chosen, str) or len(license_chosen.strip()) > 64:
        raise Rejected('invalid-area', f'{AREA} must be a short string')
    license_minimum = finite(license_renewal_need.options.get('minimum', 0), 'minimum', maximum=100_000)
    required = words(license_renewal_need.options.get('license_renewal_need_requires', []), 'license_renewal_need_requires')
    return LicenseRenewalNeedDraft(license_renewal_need.text, license_chosen.strip().casefold(), license_minimum), frozenset(tag.casefold() for tag in required)


def review_areas(license_rules):
    areas = license_rules.get('collection_coverage', [])
    if not isinstance(areas, list) or len(areas) > 100:
        raise Rejected('invalid-areas', 'areas must be a bounded list')
    normal = [value.strip().casefold() for value in words(areas, 'collection_coverage')]
    if len(set(normal)) != len(normal) or any(len(value) > 64 for value in normal):
        raise Rejected('invalid-areas', 'area names must be distinct after normalization')
    if areas != normal:
        raise Rejected('invalid-areas', 'published areas must use their canonical lowercase names')
    default = license_rules.get('collection_default', '')
    if normal and default not in normal:
        raise Rejected('invalid-default-area', 'default_area must belong to published coverage')
    return normal


def allow_required_terms(required, license_rules):
    if 'license_renewal_need_allowed_facets' not in license_rules:
        return
    allowed = {tag.casefold() for tag in words(license_rules['license_renewal_need_allowed_facets'], 'license_renewal_need_allowed_facets')}
    if not required <= allowed:
        raise Rejected('invalid-required-tag', 'one or more constraints are outside this catalog')


LICENSE_RENEWAL_NEED = {'duration_months': (36.0, 'min'), 'allowed_copies': (60000.0, 'min'), 'contract_use_pct': (100.0, 'min'), 'renewal_review_days': (90.0, 'max')}


def read_license_renewal_need(options):
    license_payload = options.get('license_renewal_need', {})
    if not isinstance(license_payload, dict):
        raise Rejected('invalid-license-requirements', 'supply requirements as named measurements')
    unknown = license_payload.keys() - LICENSE_RENEWAL_NEED.keys()
    if unknown:
        raise Rejected('unsupported-license-measurement', 'unrecognized measures: ' + ', '.join(sorted(unknown)))
    return {name: finite(value, name, maximum=LICENSE_RENEWAL_NEED[name][0])
            for name, value in license_payload.items()}
