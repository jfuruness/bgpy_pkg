import json
import random
from functools import cache
from ipaddress import ip_network
from pathlib import Path
from typing import ClassVar

from frozendict import frozendict

from bgpy.shared.enums import Relationships
from bgpy.simulation_engine.announcement import Announcement as Ann

from .bgp import BGP


@cache
def load_traffic_engineering_behaviors(json_path: Path) -> frozendict:
    """Loads the per-AS traffic engineering behaviors JSON (cached per path)

    The JSON maps origin ASN -> provider ASN -> behavior, e.g.
    {"1050": {"53667": {"category": "export-to-some",
                        "prepending": [true, false],
                        "export_ratio": 0.5,
                        "superprefix_ratio": 0.0}}}
    """

    if not json_path.exists():
        raise FileNotFoundError(
            f"Traffic engineering behaviors file not found at {json_path}. "
            "Set BGPExport2Some.traffic_engineering_behaviors_path to its location, "
            "or set BGPExport2Some.traffic_engineering_behaviors to the data directly."
        )

    with json_path.open() as f:
        data = json.load(f)

    return frozendict({int(asn): providers for asn, providers in data.items()})


class BGPExport2Some(BGP):
    """BGP that exports to only some of its providers (export-to-some)

    Customer and peer interfaces are export-to-all. For each provider the AS
    exports the announcement with that provider's measured export ratio. The
    other providers get a superprefix or a separate prefix instead (only for
    prefixes this AS originates), or nothing when their export ratio is 0.
    Announcements to a provider may also be path prepended, as measured.

    Behaviors come from a traffic engineering behaviors JSON (see
    load_traffic_engineering_behaviors). ASes or providers missing from it use
    DEFAULT_EXPORT_RATIO, no prepending and a superprefix ratio of 0.
    """

    name: str = "BGP E2S"

    DEFAULT_EXPORT_RATIO: ClassVar[float] = 0.5
    # Number of times the origin prepends its own ASN (3 is the measured average)
    PREPEND_COUNT: ClassVar[int] = 3

    # Loaded lazily from this path on first use
    traffic_engineering_behaviors_path: ClassVar[Path] = (
        Path.home() / "data" / "traffic_engineering_behaviors.json"
    )
    # Set this to use the data directly instead of loading it from the path
    traffic_engineering_behaviors: ClassVar[frozendict | None] = None

    # Origin prefixes that get traffic engineering (prepending, superprefix or
    # separate prefix). None applies it to every prefix this AS originates
    te_prefixes: ClassVar[frozenset[str] | None] = None

    # Set per trial to fix every random choice below (the same in every
    # scenario config and percent adoption); None draws from the random module
    te_seed: int | None = None

    @property
    def traffic_engineering_behaviors_dict(self) -> frozendict:
        if self.traffic_engineering_behaviors is not None:
            return self.traffic_engineering_behaviors
        return load_traffic_engineering_behaviors(
            self.traffic_engineering_behaviors_path
        )

    def _te_random(self, *key):
        """The random source for one choice, identified by key"""

        if self.te_seed is None:
            # Fix this AS's choices for the trial (policies are recreated every
            # trial) so each propagation round makes the same ones. Otherwise
            # BGPFull would see a different ann in a later round and resend it
            self.te_seed = random.getrandbits(64)
        return random.Random(  # noqa: S311 (simulation, not cryptography)
            "|".join(str(x) for x in (self.te_seed, self.as_.asn, *key))
        )

    def _is_te_ann(self, ann: Ann) -> bool:
        """True if this AS originates ann and applies traffic engineering to it"""

        return ann.recv_relationship == Relationships.ORIGIN and (
            self.te_prefixes is None or ann.prefix in self.te_prefixes
        )

    def _propagate(
        self,
        propagate_to: Relationships,
        send_rels: set[Relationships],
    ) -> None:
        """Modified propagation logic to export to a subset of providers

        export-to-some is only applied to provider interfaces,
        the remaining customer and peer interfaces are export-to-all
        """

        if propagate_to.value == Relationships.PROVIDERS.value:
            neighbors = self.as_.providers
            if not neighbors:
                return
            # Decide the "some" neighbors to export to,
            # this is based off weights assigned from measurement data
            some_neighbors_asns = self._provider_export_control()
            some_neighbors = [n for n in neighbors if n.asn in some_neighbors_asns]

            for _prefix, unprocessed_ann in self.local_rib.items():
                if some_neighbors and unprocessed_ann.recv_relationship in send_rels:
                    ann = unprocessed_ann.copy({"next_hop_asn": self.as_.asn})
                else:
                    continue

                for neighbor in some_neighbors:
                    ann2 = ann
                    # add path prepending based on measurement data
                    if self._is_te_ann(ann) and self._path_prepending(neighbor):
                        ann2 = self._prepend(ann)
                    # check the ann that is actually sent (it's what RIBsOut stores)
                    if ann.recv_relationship in send_rels and not self._prev_sent(
                        neighbor, ann2
                    ):
                        self._process_outgoing_ann(
                            neighbor, ann2, propagate_to, send_rels
                        )
                # decide what to send to the other neighbors who did not receive
                # the original announcement: superprefix, separate prefix, or
                # nothing. These can also be sent with path prepending
                other_neighbors = [n for n in neighbors if n not in some_neighbors]
                self._propagate_to_others(propagate_to, send_rels, other_neighbors, ann)
        else:
            super()._propagate(propagate_to, send_rels)

    def _prepend(self, ann: Ann) -> Ann:
        """Returns ann with this AS's ASN prepended PREPEND_COUNT times"""

        as_path = (self.as_.asn,) * self.PREPEND_COUNT + ann.as_path
        return ann.copy({"as_path": as_path})

    def _provider_export_control(self) -> set[int]:
        """Determine the subset of providers the AS will export to

        Uses the export ratios from the traffic engineering behaviors data
        """

        provider_weight_dict = self.traffic_engineering_behaviors_dict.get(
            self.as_.asn, {}
        )
        weights = {
            provider: provider_weight_dict.get(str(provider), {}).get(
                "export_ratio", self.DEFAULT_EXPORT_RATIO
            )
            for provider in self.as_.provider_asns
        }
        export_set = set()
        for provider, export_ratio in weights.items():
            if (
                export_ratio > 0
                and self._te_random("export", provider).random() < export_ratio
            ):
                export_set.add(provider)

        # Ensure at least one provider with weight > 0 is selected
        valid_weights = {p: w for p, w in weights.items() if w > 0}
        if not export_set and valid_weights:
            export_set.add(
                self._te_random("export_one").choices(
                    list(valid_weights), weights=list(valid_weights.values()), k=1
                )[0]
            )

        return export_set

    def _path_prepending(self, provider) -> bool:
        """Determine if the AS performs path prepending to the given provider"""

        prepending_list = (
            self.traffic_engineering_behaviors_dict.get(self.as_.asn, {})
            .get(str(provider.asn), {})
            .get("prepending", [])
        )

        if not prepending_list:
            return False

        unique_vals = set(prepending_list)
        if unique_vals == {False}:
            return False
        elif unique_vals == {True}:
            return True
        else:
            return self._te_random("prepend", provider.asn).choice(prepending_list)

    def _propagate_to_others(
        self,
        propagate_to: Relationships,
        send_rels: set[Relationships],
        other_neighbors: list,
        ann: Ann,
    ) -> None:
        """Propagation logic for providers that did not receive the original ann"""

        asn_data = self.traffic_engineering_behaviors_dict.get(self.as_.asn, {})

        for neighbor in other_neighbors:
            provider_data = asn_data.get(str(neighbor.asn), {})

            # Skip if export ratio is 0
            export_ratio = provider_data.get("export_ratio", self.DEFAULT_EXPORT_RATIO)
            if export_ratio == 0:
                continue

            # NOTE: this means the origin MUST use a dedicated prefix
            if self._is_te_ann(ann):
                # Use superprefix ratio to determine separate announcement
                superprefix_ratio = provider_data.get("superprefix_ratio", 0)
                other_ann = self._get_super_sep_prefix_ann(
                    ann, superprefix_ratio, neighbor.asn
                )
            else:
                other_ann = ann

            # though transit ASes can perform path prepending,
            # we only have measurement data for origin ASes
            other_ann2 = other_ann
            if self._is_te_ann(ann) and self._path_prepending(neighbor):
                other_ann2 = self._prepend(other_ann)

            # The origin propagates a new announcement with a superprefix or a
            # separate prefix to all providers that did not receive the original
            # (check the ann that is actually sent, it's what RIBsOut stores)
            if ann.recv_relationship in send_rels and not self._prev_sent(
                neighbor, other_ann2
            ):
                self._process_outgoing_ann(
                    neighbor, other_ann2, propagate_to, send_rels
                )

    def _get_super_sep_prefix_ann(
        self, ann: Ann, weight: float, neighbor_asn: int | None = None
    ) -> Ann:
        """Returns ann with a superprefix (with probability weight) or a separate prefix

        e.g. for 7.7.0.0/24 the superprefix is 7.7.0.0/16
        and the separate prefix is 10.7.0.0/23
        """

        if self._te_random("superprefix", neighbor_asn, ann.prefix).random() < weight:
            # Superprefix: the /16 containing the prefix (one bit shorter if the
            # prefix is already /16 or shorter)
            network = ip_network(ann.prefix)
            new_prefixlen = 16 if network.prefixlen > 16 else network.prefixlen - 1
            new_prefix = str(network.supernet(new_prefix=new_prefixlen))
        else:
            # Separate prefix: 1st octet set to the 2nd octet + 3, mask /23
            ip, _mask = ann.prefix.split("/")
            octets = ip.split(".")
            octets[0] = str(int(octets[1]) + 3)
            new_prefix = ".".join(octets) + "/23"

        return ann.copy({"prefix": new_prefix})
