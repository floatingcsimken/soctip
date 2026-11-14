"""The analyst's environment: concrete products and systems, mapped to ATT&CK platforms.

ATT&CK describes where a technique works with abstract platforms ("Identity Provider",
"Office Suite"); the analyst knows the products ("Microsoft Entra ID", "Microsoft 365").
The catalog maps one to the other. The platforms filter the candidates of the ranking and
of the technique extraction; the product names are a hint for the extraction's selection
step, which tells apart variants a platform cannot (cloud vs. domain accounts).

The environment is optional: without it nothing is filtered.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

# The attacker's own preparation (reconnaissance, resources): on no system of the
# analyst's, who cannot observe it, so its techniques are never suggested (service.py)
PREPARATION = "PRE"


@dataclass(frozen=True)
class EnvironmentItem:
    id: str
    label: str  # shown in the UI
    group: str  # UI group
    platforms: tuple[str, ...]  # ATT&CK platforms (v20.0)
    hint: str  # for the language model, in English


ENDPOINTS = "Végpontok és szerverek"
VIRTUAL = "Virtualizáció és konténerek"
CLOUD = "Felhő-infrastruktúra"
IDENTITY = "Identitás"
OFFICE = "Irodai és SaaS-alkalmazások"
NETWORK = "Hálózat"

CATALOG: tuple[EnvironmentItem, ...] = (
    EnvironmentItem("windows-workstations", "Windows-munkaállomások", ENDPOINTS, ("Windows",), "Windows workstations"),
    EnvironmentItem(
        "active-directory",
        "Windows-szerverek, Active Directory",
        ENDPOINTS,
        ("Windows",),
        "Windows servers in an Active Directory domain",
    ),
    EnvironmentItem("linux-servers", "Linux-szerverek", ENDPOINTS, ("Linux",), "Linux servers"),
    EnvironmentItem("macos", "macOS-gépek", ENDPOINTS, ("macOS",), "macOS computers"),
    EnvironmentItem("esxi", "VMware ESXi / vSphere", VIRTUAL, ("ESXi",), "VMware ESXi hypervisors"),
    EnvironmentItem("docker", "Docker", VIRTUAL, ("Containers",), "Docker containers"),
    EnvironmentItem("kubernetes", "Kubernetes", VIRTUAL, ("Containers",), "Kubernetes clusters"),
    EnvironmentItem("aws", "AWS", CLOUD, ("IaaS",), "AWS cloud infrastructure"),
    EnvironmentItem("azure", "Microsoft Azure", CLOUD, ("IaaS",), "Microsoft Azure cloud infrastructure"),
    EnvironmentItem("gcp", "Google Cloud", CLOUD, ("IaaS",), "Google Cloud infrastructure"),
    EnvironmentItem("entra-id", "Microsoft Entra ID", IDENTITY, ("Identity Provider",), "Microsoft Entra ID (Azure AD)"),
    EnvironmentItem("okta", "Okta vagy más SSO", IDENTITY, ("Identity Provider",), "an SSO identity provider such as Okta"),
    EnvironmentItem("adfs", "AD FS (federáció)", IDENTITY, ("Identity Provider", "Windows"), "AD FS federation servers"),
    EnvironmentItem(
        "microsoft-365",
        "Microsoft 365",
        OFFICE,
        ("Office Suite", "SaaS"),
        "Microsoft 365 (Exchange Online, SharePoint, Teams)",
    ),
    EnvironmentItem("google-workspace", "Google Workspace", OFFICE, ("Office Suite", "SaaS"), "Google Workspace"),
    EnvironmentItem(
        "exchange-server",
        "Helyi Exchange-szerver",
        OFFICE,
        ("Office Suite", "Windows"),
        "an on-premises Exchange server",
    ),
    EnvironmentItem("other-saas", "Egyéb SaaS (pl. Salesforce, Slack)", OFFICE, ("SaaS",), "SaaS applications"),
    EnvironmentItem("firewalls-vpn", "Tűzfalak, VPN-átjárók", NETWORK, ("Network Devices",), "firewalls and VPN gateways"),
    EnvironmentItem("routers", "Routerek, switchek", NETWORK, ("Network Devices",), "routers and switches"),
)
BY_ID = {item.id: item for item in CATALOG}


class UnknownEnvironmentError(ValueError):
    def __init__(self, ids: Iterable[str]) -> None:
        self.ids = sorted(ids)
        super().__init__(f"unknown environment items: {', '.join(self.ids)}")


@dataclass(frozen=True)
class Environment:
    """The resolved choice: ATT&CK platforms to keep, and hints for the language model."""

    platforms: frozenset[str] = frozenset()  # empty: no filter
    hints: tuple[str, ...] = ()

    def allows(self, technique_platforms: Iterable[str]) -> bool:
        """The ranking's rule: techniques without platform data are kept."""
        technique_platforms = set(technique_platforms)
        return not self.platforms or not technique_platforms or bool(self.platforms & technique_platforms)


def resolve(ids: Iterable[str]) -> Environment:
    ids = list(dict.fromkeys(ids))
    unknown = [i for i in ids if i not in BY_ID]
    if unknown:
        raise UnknownEnvironmentError(unknown)
    items = [BY_ID[i] for i in ids]
    return Environment(frozenset(p for item in items for p in item.platforms), tuple(item.hint for item in items))


def is_preparation_only(technique_platforms: Iterable[str]) -> bool:
    platforms = set(technique_platforms)
    return bool(platforms) and platforms <= {PREPARATION}
