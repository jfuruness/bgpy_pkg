from .bgp_full import BGPFull
from .bgp_no_export2some import BGPNoExport2Some


class BGPFullNoExport2Some(BGPFull, BGPNoExport2Some):
    """BGPNoExport2Some with withdrawals, ribs in and out"""

    name: str = "BGPFull No-E2S"
