from bgpy.simulation_engine.policies.bgp import BGPNoExport2Some

from .aspa import ASPA


class ASPANoExport2Some(ASPA, BGPNoExport2Some):
    """ASPA that does not export to its highest ASN provider"""

    name: str = "ASPA No-E2S"
