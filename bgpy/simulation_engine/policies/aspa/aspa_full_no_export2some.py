from bgpy.simulation_engine.policies.bgp import BGPFullNoExport2Some

from .aspa_full import ASPAFull


class ASPAFullNoExport2Some(ASPAFull, BGPFullNoExport2Some):
    """ASPAFull that does not export to its highest ASN provider"""

    name: str = "ASPAFull No-E2S"
