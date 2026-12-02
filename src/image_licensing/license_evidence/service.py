from collections import Counter

from ..contracts import Rejected
from .contracts import ImageLicenseTermContext, ImageLicenseTermHold
from .observations import license_observation_window, explain_feature, verify_license_provenance, bind_explain_observation 





def context_for_image_license_terms(license_matches, license_criteria, license_edition, traffic):
    license_routing = {}
    screened = []
    holds = Counter()
    for license_match in license_matches:
        try:
            if not license_observation_window(license_match, license_edition, license_criteria.license_renewal_need):
                holds['business-reading-too-old'] += 1
                continue
            proved, license_reason = verify_license_provenance(license_match, license_edition, license_criteria)
            value = ImageLicenseTermHold(license_reason) if license_reason else explain_feature(license_match, license_criteria, license_edition, license_routing)
            if not isinstance(value, ImageLicenseTermHold):
                value = bind_explain_observation(value, license_criteria, license_edition)
            if proved is not None and not isinstance(value, ImageLicenseTermHold):
                value = value.enrich(provenance=proved)
        except Rejected as write_renewal_reply:
            value = ImageLicenseTermHold('malformed-' + write_renewal_reply.code.removeprefix('invalid-'))
        if isinstance(value, ImageLicenseTermHold):
            holds[value.code] += 1
        else:
            screened.append(value)
    return ImageLicenseTermContext(tuple(screened), dict(holds), license_routing)
