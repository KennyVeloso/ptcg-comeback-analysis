"""Read pre-decision boards and use the engine's terminal log to label each game."""
from collections import defaultdict


def game_results(episode):
    results = []
    for frame in episode["steps"][0][0].get("visualize", []):
        for event in frame.get("logs", []):
            if event.get("type") == "Result":
                result = event["result"]
                if result != frame["current"]["result"] or result not in (0, 1, 2):
                    raise ValueError("Inconsistent terminal result")
                results.append(result)
    return results


def boards_by_game(episode):
    games = defaultdict(list)
    for step, sides in enumerate(episode["steps"]):
        # The inactive side may still hold a board from an earlier decision.
        for actor, side in enumerate(sides):
            if side["status"] != "ACTIVE":
                continue
            board = side["observation"].get("current")
            if board and board["turn"] > 0 and board["yourIndex"] == actor:
                games[board["round"]].append((step, board))
    return games


def first_deficit(episode_id, number, winner, boards):
    timeline = []
    case = None
    for step, board in boards:
        players = board["players"]
        prizes = [len(side["prize"]) for side in players]
        if not timeline or prizes != timeline[-1]["prizes"]:
            timeline.append({"step": step, "turn": board["turn"], "prizes": prizes})
        if case is None:
            if abs(prizes[0] - prizes[1]) < 2:
                continue
            player = int(prizes[1] > prizes[0])
            bench = players[player]["bench"]
            case = {
                "episode": episode_id, "game": number, "player": player,
                "won": player == winner, "turn": board["turn"], "step": step,
                "ownPrizes": prizes[player], "oppPrizes": prizes[1-player],
                "reserveEnergy": int(any(p and p.get("energies") for p in bench)),
                "maxDeficit": 0, "leadStep": None, "leadTurn": None,
            }
        player = case["player"]
        gap = prizes[player] - prizes[1-player]
        case["maxDeficit"] = max(case["maxDeficit"], gap)
        if gap < 0 and case["leadStep"] is None:
            case["leadStep"], case["leadTurn"] = step, board["turn"]
    if case:
        case["timeline"] = timeline
    return case


def extract_episode(episode):
    eid = episode["info"]["EpisodeId"]
    if episode["statuses"] != ["DONE", "DONE"]:
        return [], [], "unfinished"
    results = game_results(episode)
    boards = boards_by_game(episode)
    if not results or len(results) != len(boards) or set(boards) != set(range(1, len(results) + 1)):
        return [], [], "incomplete log"
    score = [0, 0]
    games, cases = [], []
    for number, winner in enumerate(results, 1):
        before = [p["win"] for p in boards[number][0][1]["players"]]
        if before != score:
            raise ValueError(f"{eid} game {number}: series score disagrees with game results")
        games.append((eid, number, winner))
        if winner in (0, 1):
            score[winner] += 1
            case = first_deficit(eid, number, winner, boards[number])
            if case:
                cases.append(case)
    rewards = episode["rewards"]
    if (score[0] > score[1]) != (rewards[0] > rewards[1]) or (score[1] > score[0]) != (rewards[1] > rewards[0]):
        raise ValueError(f"{eid}: series result disagrees with rewards")
    return games, cases, None
