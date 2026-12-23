"""The shells never hold the location service open. Run: python3 -m unittest discover -s tests

GeoClue finds the computer by scanning Wi-Fi, and scans again 10 seconds after each scan while a client wants a precise
place (WIFI_SCAN_TIMEOUT_HIGH_ACCURACY; Qt asks for "exact"). HalcyonLocation and the weather each held it open from
login on, so the card kept leaving its channel to scan: slow Wi-Fi and requests that time out.
A place is asked for with update(timeout), after which Qt lets GeoClue go."""

import re
import unittest
from pathlib import Path

QS = Path(__file__).resolve().parent.parent / "dots/.config/quickshell"


def code(path):
    return "\n".join(line for line in path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith(("//", "*")))


class LocationScanTest(unittest.TestCase):
    def sources(self):
        found = [(p, code(p)) for p in QS.rglob("*.qml")]
        return [(p, text) for p, text in found if "PositionSource {" in text]

    def test_places_are_asked_for_once_not_held_open(self):
        self.assertTrue(self.sources())
        for path, text in self.sources():
            for match in re.finditer(r"PositionSource \{\s*id: (\w+)(.*?)\n    \}", text, re.S):
                name, body = match.groups()
                self.assertNotRegex(body, r"\bactive:|\bupdateInterval:", path.name)
                self.assertNotRegex(text, rf"\b{name}\.(start\(|active = true)", path.name)
                self.assertRegex(text, rf"\b{name}\.update\(\d{{4,5}}\)", path.name)

    def test_and_not_often(self):
        for path, text in self.sources():
            timer = re.search(r"interval: (\d+) \* 60 \* 60 \* 1000\n(?:(?!interval).)*?\.update\(", text, re.S)
            self.assertIsNotNone(timer, path.name)
            self.assertGreaterEqual(int(timer.group(1)), 1, path.name)

    def test_the_weather_keeps_a_place_it_found(self):
        # Changed in place, `location` told nothing: the fallback timer then dropped the place after 20 seconds.
        self.assertNotRegex(code(QS / "Hal/services/Weather.qml"), r"location\.(valid|lat|long|lon) = ")


if __name__ == "__main__":
    unittest.main()
