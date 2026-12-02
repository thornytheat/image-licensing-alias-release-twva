from dataclasses import dataclass, field

from ..contracts import ImageLicenseTermMatch


@dataclass(frozen=True)
class ImageLicenseTermSelection:
    found: tuple[ImageLicenseTermMatch, ...]
    holds: dict[str, int] = field(default_factory=dict)
    notes: tuple[str, ...] = ()
    route: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ImageLicenseTermMerit:
    relevance: float
    situation: float
    available: float

    @classmethod
    def of(cls, license_match):
        return cls(license_match.license_score, license_match.license_signals['explain_observed_value'], license_match.license_signals.get('explain_clearance_quantity') or 0.0)
