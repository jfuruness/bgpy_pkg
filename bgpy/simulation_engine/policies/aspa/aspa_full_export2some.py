from typing import TYPE_CHECKING

from bgpy.shared.enums import Relationships
from bgpy.simulation_engine.policies.bgp import BGPFullExport2Some

from .aspa_export2some import remove_prepending
from .aspa_full import ASPAFull

if TYPE_CHECKING:
    from bgpy.simulation_engine import Announcement as Ann


class ASPAFullExport2Some(ASPAFull, BGPFullExport2Some):
    """ASPAFull with export-to-some, validating AS paths without path prepending"""

    name: str = "ASPAFull E2S"

    def _valid_ann(self, ann: "Ann", from_rel: Relationships) -> bool:  # type: ignore
        """ASPA validation of the AS path without path prepending"""

        return super()._valid_ann(remove_prepending(ann), from_rel)
