from .aspapp import ASPAPP
from bgpy.enums import Relationships


class ASPA_MPP(ASPAPP):
    name = "ASPA-MPP"

    def _aspapp_valid(self, ann, from_rel):
        as_dict = self.as_.as_graph.as_dict
        rpath = ann.as_path[::-1]
        n = len(rpath) - 1

        if from_rel == Relationships.CUSTOMERS:
            for i, asn in enumerate(rpath):
                aspapp_record = self.aspapp_records.get(asn)
                if (aspapp_record is not None
                        and aspapp_record.max_provider_path is not None
                        and n - i + 1 - self.UP_SLACK > aspapp_record.max_provider_path):
                    return False
            return True

        elif from_rel == Relationships.PEERS:
            for i, asn in enumerate(rpath):
                aspapp_record = self.aspapp_records.get(asn)
                if (aspapp_record is not None
                        and aspapp_record.max_provider_path is not None
                        and n - i - self.UP_SLACK > aspapp_record.max_provider_path):
                    return False
            return True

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
            mpc = aspapp_record.max_provider_path

            if i <= k0:
                if mpc is not None and (k0 - i - self.UP_SLACK) > mpc:
                    return False

            if i >= k1:
                if mpc is not None and (i - k1 - self.UP_SLACK) > mpc:
                    return False

        if (self.aspapp_records[self.as_.asn].max_provider_path is not None
                and (n + 1 - k1 - self.DOWN_SLACK) > self.aspapp_records[self.as_.asn].max_provider_path):
            return False

        return True


class ASPA_MPP1(ASPA_MPP):
    name = "ASPA-MPP1"
    UP_SLACK: int = 1
    DOWN_SLACK: int = 1


class ASPA_MPP2(ASPA_MPP):
    name = "ASPA-MPP2"
    UP_SLACK: int = 2
    DOWN_SLACK: int = 2


class ASPA_MPP3(ASPA_MPP):
    name = "ASPA-MPP3"
    UP_SLACK: int = 3
    DOWN_SLACK: int = 3
