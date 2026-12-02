import csv
import json
import unittest
from collections import Counter
from pathlib import Path

from analysis.extract import first_deficit


DATA = Path(__file__).resolve().parents[1] / "docs" / "data"


def board(turn, left, right):
    return {"turn": turn, "players": [
        {"prize": [None] * left, "bench": [{"energies": [8]}]},
        {"prize": [None] * right, "bench": []},
    ]}


class FirstDeficitTests(unittest.TestCase):
    def test_tie_is_not_a_lead_and_second_deficit_does_not_change_subject(self):
        boards = [(4, board(1, 6, 6)), (7, board(3, 6, 3)), (10, board(4, 3, 3)),
                  (12, board(4, 2, 3)), (16, board(5, 1, 3))]
        result = first_deficit(100, 1, 0, boards)
        self.assertEqual((result["player"], result["step"], result["leadStep"]), (0, 7, 12))
        self.assertEqual((result["reserveEnergy"], result["maxDeficit"], result["won"]), (1, 3, True))

    def test_game_can_be_decided_without_a_visible_lead_change(self):
        rows = [(1, board(1, 6, 6)), (12, board(2, 4, 6))]
        case = first_deficit(100, 1, 1, rows)
        self.assertTrue(case["won"])
        self.assertIsNone(case["leadStep"])
        self.assertIsNone(first_deficit(100, 2, 1, [(17, board(2, 5, 6))]))


class PublishedDataTests(unittest.TestCase):
    def test_exported_csv_matches_chart_and_each_replay(self):
        summary = json.loads((DATA / "summary.json").read_bytes())
        games = json.loads((DATA / "cases.json").read_bytes())
        with (DATA / "first-deficits.csv").open(encoding="utf-8", newline="") as f:
            rows = {(int(r["episode"]), int(r["game"])): r for r in csv.DictReader(f)}
        self.assertEqual(len(games), len(rows))
        self.assertEqual(len(rows), summary["cohort"])
        self.assertEqual(sum(int(r["won"]) for r in rows.values()), summary["wins"])
        counts = Counter()
        for game in games:
            csv_row = rows[game["episode"], game["game"]]
            subject = game["player"]
            moments = game["timeline"]
            first = next(m for m in moments if abs(m["prizes"][0] - m["prizes"][1]) >= 2)
            self.assertEqual(game["step"], first["step"])
            self.assertGreaterEqual(first["prizes"][subject] - first["prizes"][1-subject], 2)
            self.assertEqual(int(csv_row["won"]), int(game["won"]))
            counts[game["reserveEnergy"], game["won"]] += 1
        for group in summary["energy"]:
            energy = group["reserveEnergy"]
            self.assertEqual(counts[energy, True], group["wins"])
            self.assertEqual(counts[energy, True] + counts[energy, False], group["n"])
