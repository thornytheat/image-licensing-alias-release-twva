from dataclasses import dataclass, field

from ..contracts import ImageLicenseTermMatch


@dataclass(frozen=True)
class ImageLicenseTermContext:
    license_matches: tuple[ImageLicenseTermMatch, ...]
    held: dict[str, int]
    license_decision: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ImageLicenseTermReading:
    value: float
    observed_at: int
    license_version: int
    marker: str


@dataclass(frozen=True)
class ImageLicenseTermHold:
    code: str
