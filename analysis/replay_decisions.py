"""Readable, single-choice decisions from Kaggle's version-2 PTCG replays.

Choice IDs and area meanings: https://matsuoinstitute.github.io/cabt/api.html
attack_names.csv keeps the attackId/name fields of AllAttack() from Kaggle's
cabt/cg/cg.dll in kaggle-environments commit 5a4a7282b5d49fca7eb72efac00aa3781ec780ec.
Card names come from the replay itself. Only ID/name pairs are carried over
from the opening spectator frame. Every displayed position uses the actor's
own observation and the action returned to that observation at the next step.
"""

import csv
from functools import lru_cache
from pathlib import Path


ENERGY_NAMES = {
    "G": "Grass", "R": "Fire", "W": "Water", "L": "Lightning",
    "P": "Psychic", "F": "Fighting", "D": "Darkness", "M": "Metal",
}
AREAS = {2: "hand", 3: "discard", 4: "active", 5: "bench"}


@lru_cache(maxsize=1)
def attack_names():
    with Path(__file__).with_name("attack_names.csv").open(encoding="utf-8", newline="") as source:
        return {int(row["attack_id"]): row["name"] for row in csv.DictReader(source)}


def card_names(episode):
    frames = episode["steps"][0][0].get("visualize") or []
    if not frames:
        return {}
    names = {}
    for player in frames[0]["current"]["players"]:
        for card in player.get("deck") or []:
            if card and card.get("name"):
                name = card["name"]
                for symbol, text in ENERGY_NAMES.items():
                    name = name.replace("{" + symbol + "}", text)
                names[card["id"]] = name
    return names


def location(player, area, index, names):
    """Name a visible card and disambiguate two Pokémon in separate bench slots."""
    zone = AREAS.get(area)
    if not zone:
        return None
    cards = player.get(zone) or []
    if not isinstance(index, int) or not 0 <= index < len(cards) or not cards[index]:
        return None
    name = names.get(cards[index]["id"])
    if name and zone == "bench":
        return f"{name} (bench {index + 1})"
    if name and zone == "active":
        return f"{name} (active)"
    return name


def option_label(option, player, names):
    kind = option["type"]
    if kind == 12:
        return "Retreat"
    if kind == 13:
        name = attack_names().get(option.get("attackId"))
        return f"Attack with {name}" if name else None
    if kind == 14:
        return "End turn"
    area = 2 if kind == 7 else option.get("area")
    source = location(player, area, option.get("index"), names)
    if not source:
        return None
    if kind == 7:
        return f"Play {source}"
    if kind == 10:
        return f"Use the Ability of {source}"
    if kind == 11:
        return f"Discard {source}"
    target = location(player, option.get("inPlayArea"), option.get("inPlayIndex"), names)
    if target and kind == 8:
        return f"Attach {source} to {target}"
    if target and kind == 9:
        return f"Evolve {target} into {source}"
    return None


def visible_pokemon(card, names):
    if not card:
        return "Face down"
    name = names.get(card["id"], f"Card #{card['id']}")
    return f"{name} ({card['hp']}/{card['maxHp']} HP)"


def next_position(next_step, previous, names):
    """Report observable changes at the very next input prompt, if available."""
    for actor, entry in enumerate(next_step):
        observation = entry["observation"]
        state = observation.get("current")
        if entry["status"] != "ACTIVE" or not state or state["round"] != previous["round"]:
            continue
        changes = []
        for i, (before, after) in enumerate(zip(previous["players"], state["players"])):
            seat = "AB"[i]
            if len(before["prize"]) != len(after["prize"]):
                changes.append(f"Player {seat} has {len(after['prize'])} Prizes left.")
            before_active = next(iter(before["active"]), None)
            after_active = next(iter(after["active"]), None)
            if after_active and before_active and after_active["serial"] == before_active["serial"]:
                if after_active["hp"] != before_active["hp"]:
                    name = names.get(after_active["id"], f"Player {seat}'s active Pokémon")
                    changes.append(f"{name} went from {before_active['hp']} to {after_active['hp']} HP.")
            elif after_active:
                changes.append(f"Player {seat}'s active Pokémon is now {names.get(after_active['id'], 'face down')}.")
            if before["handCount"] != after["handCount"]:
                changes.append(f"Player {seat}'s hand went from {before['handCount']} to {after['handCount']} cards.")
        if changes:
            return " ".join(changes[:2])
        selection = observation.get("select")
        if selection:
            count = len(selection["option"])
            noun = "option" if count == 1 else "options"
            return f"Player {'AB'[actor]} has {count} legal {noun} at the next prompt on turn {state['turn']}."
    return None


def decision_at(steps, step, actor, game_number, names):
    entry = steps[step][actor]
    if entry.get("status") != "ACTIVE":
        return None
    observation = entry["observation"]
    state, selection = observation.get("current"), observation.get("select")
    if not state or state["round"] != game_number or state["yourIndex"] != actor or not selection:
        return None
    if selection["type"] != 0 or selection["minCount"] != 1 or selection["maxCount"] != 1:
        return None
    options = selection["option"]
    if not 2 <= len(options) <= 8:
        return None
    response = steps[step + 1][actor]
    if response["status"] not in ("ACTIVE", "INACTIVE", "DONE"):
        return None
    action = response.get("action")
    if isinstance(action, dict):
        action = action.get("action")
    if not isinstance(action, list) or len(action) != 1:
        return None
    chosen = action[0]
    if type(chosen) is not int or not 0 <= chosen < len(options):
        return None
    players = state["players"]
    player = players[actor]
    labels = [option_label(option, player, names) for option in options]
    if None in labels or len(set(labels)) != len(labels):
        return None
    return {
        "step": step,
        "turn": state["turn"],
        "actor": actor,
        "choices": labels,
        "chosen": chosen,
        "hand": [names.get(card["id"], f"Card #{card['id']}") for card in player["hand"]],
        "active": [visible_pokemon(p["active"][0], names) if p["active"] else "Empty" for p in players],
        "bench": [[visible_pokemon(card, names) for card in p["bench"]] for p in players],
        "prizes": [len(p["prize"]) for p in players],
        "after": next_position(steps[step + 1], state, names),
    }


def decisions_for_game(episode, game_number, anchor_steps):
    """Pick up to five distinct-turn decisions close to supplied replay steps."""
    if episode["configuration"].get("version") != 2:
        return []
    steps = episode["steps"]
    names = card_names(episode)
    if not names:
        return []
    candidates = []
    for step in range(len(steps) - 1):
        for actor in (0, 1):
            decision = decision_at(steps, step, actor, game_number, names)
            if decision:
                candidates.append(decision)
    if not candidates:
        return []
    anchors = list(dict.fromkeys(x for x in anchor_steps if isinstance(x, int)))
    if not anchors:
        anchors = [candidates[0]["step"]]
    picked = []
    turns = set()
    while len(picked) < 5:
        initial_count = len(picked)
        for anchor in anchors:
            available = (d for d in candidates if d["turn"] not in turns)
            best = min(available, key=lambda d: abs(d["step"] - anchor), default=None)
            if best:
                picked.append(best)
                turns.add(best["turn"])
            if len(picked) == 5:
                break
        if len(picked) == initial_count:
            break
    return sorted(picked, key=lambda d: d["step"])
