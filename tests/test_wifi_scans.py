"""Shells read Wi-Fi status without making the card scan. Run: python3 -m unittest discover -s tests

`nmcli device wifi` (and nmxcli, which answers the same) is `device wifi list --rescan auto`: it starts a scan
whenever the last one is over 30 seconds old. Polled for the signal bar every few seconds, that kept the Wi-Fi card
scanning about every 30 seconds, and a scan takes the radio off its channel for seconds. On the Surface's Marvell
88W8897 (mwifiex) that made every network slow. Status polls read the list the card already has (`--rescan no`);
only a Wi-Fi page someone opens, or its refresh button, scans."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QS = ROOT / "dots/.config/quickshell"

# `dev wifi` / `device wifi` / `d w` followed by anything but a subcommand that does not list, or a list that does
# not say whether to rescan.
BARE = re.compile(r"""\b(?:dev|device|d)["', ]+(?:wifi|w)\b(?!["', ]+(?:connect|rescan|hotspot|show-password))"""
                  r"""(?![^\]\n]*--rescan)""")


class WifiScanTest(unittest.TestCase):
    def test_no_poll_lists_networks_with_an_automatic_rescan(self):
        offenders = []
        for qml in QS.rglob("*.qml"):
            for number, line in enumerate(qml.read_text(encoding="utf-8").splitlines(), 1):
                if "wifi" in line and not line.lstrip().startswith("//") and BARE.search(line):
                    offenders.append(f"{qml.relative_to(ROOT)}:{number}: {line.strip()[:120]}")
        self.assertEqual(offenders, [], "a `device wifi` list without --rescan scans every 30 s when polled")

    def test_the_polls_read_the_cached_list(self):
        for path, needle in [
            ("Summit/bar/Status.qml", "dev wifi list --rescan no"),
            ("Summit/services/Network.qml", "-t -f ACTIVE,SIGNAL,SSID dev wifi list --rescan no"),
            ("Hal/services/Network.qml", "device wifi list --rescan no"),
            ("Hal/services/Network.qml", '"d", "w", "list", "--rescan", "no"'),
            ("MacShell/MacBar.qml", "dev wifi list --rescan no"),
            ("MacLock/shell.qml", "dev wifi list --rescan no"),
        ]:
            self.assertIn(needle, (QS / path).read_text(encoding="utf-8"), path)

    def test_an_opened_wifi_page_still_scans(self):
        self.assertIn("dev wifi list --rescan auto", (QS / "Summit/services/Network.qml").read_text())
        self.assertIn("Network.scan();", (QS / "Summit/side/WifiPage.qml").read_text())
        self.assertIn('"dev", "wifi", "list", "--rescan", "yes"', (QS / "Hal/services/Network.qml").read_text())


if __name__ == "__main__":
    unittest.main()
