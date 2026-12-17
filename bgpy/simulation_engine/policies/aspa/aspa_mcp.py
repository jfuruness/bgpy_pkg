from typing import TYPE_CHECKING

from bgpy.shared.enums import Relationships

from .aspapp import ASPAPP

if TYPE_CHECKING:
    from bgpy.simulation_engine import Announcement as Ann



class ASPA_MCP(ASPAPP):
    name = "ASPA-MCP"

    def _aspapp_valid(self, ann: "Ann", from_rel: Relationships) -> bool:
        as_dict = self.as_.as_graph.as_dict
        rpath = ann.as_path[::-1]
        n = len(rpath) - 1

        # Case 1: Received from customer
        # i - slack <= mcc_i
        if from_rel == Relationships.CUSTOMERS:
            for i, asn in enumerate(rpath):
                aspapp_record = self.aspapp_records.get(asn)
                if (aspapp_record is not None
                        and aspapp_record.max_customer_path is not None
                        and i - self.DOWN_SLACK > aspapp_record.max_customer_path):
                    return False

            if (self.aspapp_records[self.as_.asn].max_customer_path is not None
                    and n + 1 - self.DOWN_SLACK > self.aspapp_records[self.as_.asn].max_customer_path):
                return False
            return True

        # Case 2: Received from peer
        # i - slack <= mcc_i
        elif from_rel == Relationships.PEERS:
            for i, asn in enumerate(rpath):
                aspapp_record = self.aspapp_records.get(asn)
                if (aspapp_record is not None
                        and aspapp_record.max_customer_path is not None
                        and i - self.DOWN_SLACK > aspapp_record.max_customer_path):
                    return False
            return True

        # Case 3: Received from provider
        elif from_rel == Relationships.PROVIDERS:
            path_asns = set(rpath)

            peak = self._find_peak(rpath, n, as_dict, path_asns)
            if peak is not None:
                return self._check_peak(rpath, n, as_dict, peak[0], peak[1])

            potential = self._potential_peaks(rpath, n, as_dict, path_asns)
            if not potential:
                return True
            for k0, k1 in potential:
                if self._check_peak(rpath, n, as_dict, k0, k1):
                    return True
            return False

        else:
            raise NotImplementedError("No Relationship? ( ͡• _•)")

    def _check_peak(
        self,
        rpath: tuple,
        n: int,
        as_dict: dict,
        k0: int,
        k1: int,
    ) -> bool:
        for i, asn in enumerate(rpath):
            aspapp_record = self.aspapp_records.get(asn)
            if aspapp_record is None:
                continue
            mcc = aspapp_record.max_customer_path

            if i <= k0:
                if mcc is not None and (i - self.DOWN_SLACK) > mcc:
                    return False

            if i >= k1:
                if mcc is not None and (n - i + 1 - self.DOWN_SLACK) > mcc:
                    return False

        return True


class ASPA_MCP1(ASPA_MCP):
    name = "ASPA-MCP1"
    UP_SLACK: int = 1
    DOWN_SLACK: int = 1


class ASPA_MCP2(ASPA_MCP):
    name = "ASPA-MCP2"
    UP_SLACK: int = 2
    DOWN_SLACK: int = 2


class ASPA_MCP3(ASPA_MCP):
    name = "ASPA-MCP3"
    UP_SLACK: int = 3
    DOWN_SLACK: int = 3
