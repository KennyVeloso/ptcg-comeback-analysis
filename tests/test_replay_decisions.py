import unittest

from analysis.replay_decisions import decisions_for_game


def sample_episode():
    card = {"id": 8, "name": "Basic {M} Energy"}
    private = {"id": 99, "name": "Hidden card"}
    first = {"status": "ACTIVE", "observation": {"current": None},
             "visualize": [{"current": {"players": [{"deck": [card]}, {"deck": [private]}]}}]}
    inactive = {"status": "INACTIVE", "action": [], "observation": {}}
    players = [
        {"active": [], "bench": [], "hand": [{"id": 8}], "prize": [None] * 4, "handCount": 1},
        {"active": [], "bench": [], "hand": None, "prize": [None] * 2, "handCount": 3},
    ]
    observed = {
        "status": "ACTIVE",
        "action": [1],
        "observation": {
            "current": {"round": 1, "turn": 6, "yourIndex": 0, "players": players},
            "select": {"type": 0, "minCount": 1, "maxCount": 1,
                       "option": [{"type": 7, "index": 0}, {"type": 14}]},
        },
    }
    response = {"status": "DONE", "action": {"action": [0]}, "observation": {}}
    return {"configuration": {"version": 2},
            "steps": [[first, inactive], [observed, inactive], [response, inactive]]}


class ReplayDecisionTests(unittest.TestCase):
    def test_previous_observation_and_response_in_same_player_slot(self):
        episode = sample_episode()
        (decision,) = decisions_for_game(episode, 1, [1])
        self.assertEqual(decision["choices"], ["Play Basic Metal Energy", "End turn"])
        self.assertEqual(decision["chosen"], 0)
        self.assertEqual(decision["hand"], ["Basic Metal Energy"])
        self.assertNotIn("Hidden card", repr(decision))
        self.assertEqual(decisions_for_game(episode, 2, [1]), [])

    def test_skip_ambiguous_or_incomplete_actions(self):
        for action in ([], [0, 1], [2], None):
            with self.subTest(action=action):
                episode = sample_episode()
                episode["steps"][2][0]["action"] = action
                self.assertEqual(decisions_for_game(episode, 1, [1]), [])
        episode = sample_episode()
        episode["steps"][1][0]["observation"]["select"]["option"] = [{"type": 14}] * 2
        self.assertEqual(decisions_for_game(episode, 1, [1]), [])


if __name__ == "__main__":
    unittest.main()
