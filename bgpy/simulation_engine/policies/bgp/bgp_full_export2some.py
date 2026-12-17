from .bgp_export2some import BGPExport2Some
from .bgp_full import BGPFull


class BGPFullExport2Some(BGPFull, BGPExport2Some):
    """BGPExport2Some with withdrawals, ribs in and out"""

    name: str = "BGPFull E2S"
