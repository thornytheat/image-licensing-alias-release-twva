from dataclasses import dataclass

from ..contracts import ImageLicenseTermMatch


@dataclass(frozen=True)
class ImageLicenseTermScreening:
    license_eligible: tuple[ImageLicenseTermMatch, ...]
    license_rejections: dict[str, int]


@dataclass(frozen=True)
class ImageLicenseTermClearance:
    code: str | None = None
    quantity: float | None = None
    details: tuple[str, ...] = ()

    @property
    def usable(self):
        return self.code is None
