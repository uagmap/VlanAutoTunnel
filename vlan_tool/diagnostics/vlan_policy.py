"""Port-description rules for expected client VLAN (shared pool vs static)."""

from __future__ import annotations

import re

from vlan_tool import site


def expected_vlans_for_port(
    description: str | None,
    *,
    access_vlan: int | None = None,
    vlan_alt: int | None = None,
) -> tuple[set[int] | None, str]:
    if vlan_alt is None:
        vlan_alt = site.SHARED_ALT_VLAN
    token = (description or "").split()[0] if (description or "").strip() else ""
    if token and re.match(site.SHARED_PORT_RE, token, re.IGNORECASE):
        return (
            {site.SHARED_VLAN, vlan_alt},
            f"shared-port ({token}): VLAN {site.SHARED_VLAN} or {vlan_alt}",
        )
    if token and re.match(site.STATIC_PORT_RE, token, re.IGNORECASE):
        if access_vlan is not None:
            return {access_vlan}, f"static-port ({token}): static access VLAN {access_vlan}"
        return None, f"static-port ({token}): static VLAN (read access VLAN from switch config)"
    if token:
        return None, f"unknown port class ({token!r}): no shared/static prefix rule"
    return None, "no port description — cannot infer VLAN policy"
