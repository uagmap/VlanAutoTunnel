from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from vlan_tool.models import FreeVlanResult, VlanRange
from vlan_tool.provisioning.discovery import select_vlans_for_plan
from vlan_tool.vendors import cisco_ios
from vlan_tool.vendors.cisco_ios import CiscoIOSDriver


class FakeDriver:
    vendor_key = "fake"
    capabilities = SimpleNamespace(free_vlan_search=True)

    def __init__(self, free: list[int]):
        self.free = free

    def find_free_vlan(self, session, ranges, exclude=frozenset()):
        for vlan in self.free:
            if vlan not in exclude:
                return FreeVlanResult(vlan, "non-existent", "")
        return None


class MultiVlanTests(unittest.TestCase):
    def _select(self, driver, **kw):
        return select_vlans_for_plan(
            session=None, driver=driver, vlan_ranges=[], requested_vlan=None, **kw
        )

    def test_picks_distinct_vlans(self):
        got = self._select(FakeDriver([10, 11, 12, 13]), count=3)
        self.assertEqual([v for v, _ in got], [10, 11, 12])

    def test_not_enough_free(self):
        with self.assertRaises(RuntimeError):
            self._select(FakeDriver([10]), count=2)

    def test_requested_vlan(self):
        got = select_vlans_for_plan(
            session=None, driver=FakeDriver([]), vlan_ranges=[], requested_vlan=77, count=1
        )
        self.assertEqual(got, [(77, "requested-vlan")])

    def test_cisco_exclude_skips_free_svi(self):
        svis = {
            10: {"shutdown": True, "description": "free"},
            11: {"shutdown": True, "description": "free"},
        }
        with (
            patch.object(cisco_ios, "_get_cisco_int_desc_output", return_value=""),
            patch.object(cisco_ios, "_parse_cisco_svi_rows", return_value=svis),
            patch.object(cisco_ios, "_collect_cisco_existing_vlans", return_value={10, 11}),
        ):
            res = CiscoIOSDriver().find_free_vlan(None, [VlanRange(10, 12)], frozenset({10}))
        self.assertEqual(res.vlan_id, 11)


if __name__ == "__main__":
    unittest.main()
