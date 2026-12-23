"""Cross-check the human-facing catalogue and PR counts without emitting events."""
import json
import re
import unittest
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "docs" / "telemetry"
CATEGORY = {
    "business": "negocio",
    "authentication": "autenticación",
    "performance": "rendimiento",
    "errors": "errores",
    "navigation": "navegación",
}
CADENCE = {"hourly": "cada hora", "nightly": "cada noche", "immediate": "en el momento"}
ORIGIN = {"mandatory": "obligatorio", "identified": "identificada"}


def table(plan, number):
    heading = f"## {number}. "
    text = plan.split("\n" + heading, 1)[1].split("\n## ", 1)[0]
    rows = (line for line in text.splitlines() if line.startswith("| "))
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows][2:]


class PlanSummary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = (BASE / "telemetry-plan.md").read_text(encoding="utf-8")
        schema = json.loads((BASE / "event-schemas.json").read_text(encoding="utf-8"))
        cls.events = {key: value["x-nexova"] for key, value in schema["definitions"].items()}

    def test_catalogue_has_one_correct_row_per_event(self):
        rows = table(self.plan, 5)
        self.assertCountEqual([row[0].strip("`") for row in rows], self.events.keys())
        for name, origin, category, delivery, cadence in rows:
            with self.subTest(name=name):
                event = self.events[name.strip("`")]
                self.assertEqual(
                    (origin, category, delivery, cadence),
                    (ORIGIN[event["origin"]], CATEGORY[event["category"]],
                     event["delivery"], CADENCE[event["cadence"]]),
                )

    def test_pr_totals_match_schema(self):
        summary = dict(table(self.plan, 12))
        mandatory = {key for key, meta in self.events.items() if meta["origin"] == "mandatory"}
        categories = Counter(CATEGORY[meta["category"]] for meta in self.events.values())
        self.assertEqual(int(summary["Eventos"]), len(self.events))
        self.assertEqual(int(summary["Obligatorios"].split(":")[0]), len(mandatory))
        self.assertCountEqual(re.findall(r"`([^`]+)`", summary["Obligatorios"]), mandatory)
        self.assertEqual(int(summary["Identificados"].split(",")[0]), len(self.events) - len(mandatory))
        counts = re.findall(r"(\w+) \((\d+)\)", summary["Categorías"])
        self.assertCountEqual([(key, int(n)) for key, n in counts], categories.items())


if __name__ == "__main__":
    unittest.main()
