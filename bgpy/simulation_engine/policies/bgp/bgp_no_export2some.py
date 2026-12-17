from bgpy.shared.enums import Relationships

from .bgp import BGP


class BGPNoExport2Some(BGP):
    """BGP that does not export to one of its providers

    As implemented, the provider with the highest ASN is not exported to
    (an AS with a single provider still exports to it). Customer and peer
    interfaces are export-to-all.
    """

    name: str = "BGP No-E2S"

    def _propagate(
        self,
        propagate_to: Relationships,
        send_rels: set[Relationships],
    ) -> None:
        """Do not propagate any announcements to the highest ASN provider"""

        if propagate_to.value == Relationships.PROVIDERS.value:
            neighbors = self.as_.providers

            num = max(1, len(neighbors) - 1)
            some_neighbors = sorted(neighbors, key=lambda n: n.asn)[:num]

            for _prefix, unprocessed_ann in self.local_rib.items():
                if neighbors and unprocessed_ann.recv_relationship in send_rels:
                    ann = unprocessed_ann.copy({"next_hop_asn": self.as_.asn})
                else:
                    continue

                for neighbor in some_neighbors:
                    if ann.recv_relationship in send_rels and not self._prev_sent(
                        neighbor, ann
                    ):
                        self._process_outgoing_ann(
                            neighbor, ann, propagate_to, send_rels
                        )
        else:
            super()._propagate(propagate_to, send_rels)
