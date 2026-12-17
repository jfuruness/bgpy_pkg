from typing import TYPE_CHECKING

from bgpy.shared.enums import Relationships
from bgpy.simulation_engine.policies.bgp import BGPExport2Some

from .aspa import ASPA

if TYPE_CHECKING:
    from bgpy.simulation_engine import Announcement as Ann


def remove_prepending(ann: "Ann") -> "Ann":
    """Returns ann with repeated ASNs removed from the AS path (keeps the first)"""

    if len(set(ann.as_path)) == len(ann.as_path):
        return ann
    return ann.copy({"as_path": tuple(dict.fromkeys(ann.as_path))})


class ASPAExport2Some(ASPA, BGPExport2Some):
    """ASPA with export-to-some, validating AS paths without path prepending"""

    name: str = "ASPA E2S"

    def _valid_ann(self, ann: "Ann", from_rel: Relationships) -> bool:  # type: ignore
        """ASPA validation of the AS path without path prepending"""

        return super()._valid_ann(remove_prepending(ann), from_rel)
