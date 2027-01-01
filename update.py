"""Build page/data.json from entries.json and live Premier League goal totals.

Usage: python3 update.py
Goals come from the Fantasy Premier League site, which needs no key.
"""
import datetime, json, pathlib, subprocess
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent
API = "https://fantasy.premierleague.com/api/"
TARGET = 21


def fetch(path):
    out = subprocess.run(["curl", "-sSf", "-m", "60", "--retry", "3", "-A", "Mozilla/5.0", API + path],
                         check=True, capture_output=True).stdout
    return json.loads(out)


def status(goals):
    """goals: the four players' goal counts."""
    total, blanks = sum(goals), goals.count(0)
    if total > TARGET:
        return "bust"
    if total == TARGET and not blanks:
        return "won"
    # Every blank player still needs a goal, so the lowest valid finish is total + blanks.
    if total + blanks > TARGET:
        return "stuck"
    return "in"


def rank(entries):
    """Same order as the sheet (most goals first), with unreachable and bust entries last."""
    order = {"won": 0, "in": 1, "stuck": 2, "bust": 3}
    key = lambda e: (order[e["status"]], e["total"] if e["status"] == "bust" else -e["total"])
    entries.sort(key=lambda e: (key(e), e["name"].lower()))
    for i, e in enumerate(entries):
        tied = i and key(entries[i - 1]) == key(e)
        e["rank"] = entries[i - 1]["rank"] if tied else i + 1
    return entries


def last_goal_date(element_ids):
    """The day the last of these players' goals was scored: when an entrant on 21 got there."""
    return max(h["kickoff_time"][:10] for i in element_ids
               for h in fetch(f"element-summary/{i}/")["history"] if h["goals_scored"])


def gameweek_starts(events):
    """When each gameweek starts, so the page can work out the current one at any time of day."""
    return [{"number": e["id"], "starts": e["deadline_time"]} for e in events if e["deadline_time"]]


def build(game, elements, events, when):
    if len(elements) < 400:
        raise SystemExit(f"Only {len(elements)} players in the source; refusing to update")
    by_code = {p["code"]: p for p in elements}
    goals, ids = {}, {}
    for name, code in game["players"].items():
        if code is None:  # not at a Premier League club this season, so cannot score
            goals[name] = 0
            continue
        if code not in by_code:
            raise SystemExit(f"{name} ({code}) is missing from the source; refusing to update")
        goals[name], ids[name] = by_code[code]["goals_scored"], by_code[code]["id"]
    entries = []
    for e in game["entries"]:
        if len(set(e["picks"])) != 4:
            raise SystemExit(f"{e['name']} needs four different players")
        g = [goals[p] for p in e["picks"]]
        row = {"name": e["name"], "players": [{"name": p, "goals": goals[p]} for p in e["picks"]],
               "total": sum(g), "blanks": g.count(0), "status": status(g)}
        if row["status"] == "won":
            row["reached"] = last_goal_date([ids[p] for p in e["picks"]])
        entries.append(row)
    picks = [p for e in game["entries"] for p in e["picks"]]
    players = [{"name": n, "goals": g, "picked": picks.count(n)} for n, g in goals.items()]
    players.sort(key=lambda p: (-p["goals"], -p["picked"], p["name"]))
    return {"updated": when, "gameweeks": gameweek_starts(events), "entries": rank(entries), "players": players}


if __name__ == "__main__":
    dest = HERE / "page" / "data.json"
    old = json.loads(dest.read_text()) if dest.exists() else {}
    game = json.loads((HERE / "entries.json").read_text())
    when = datetime.datetime.now(ZoneInfo("Europe/London")).strftime("%Y-%m-%dT%H:%M")
    source = fetch("bootstrap-static/")
    data = build(game, source["elements"], source["events"], when)
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    was = {p["name"]: p["goals"] for p in old.get("players", [])}
    stat = {e["name"]: e["status"] for e in old.get("entries", [])}
    print("goals changed:", [(p["name"], was[p["name"]], p["goals"]) for p in data["players"] if was.get(p["name"], p["goals"]) != p["goals"]])
    print("status changed:", [(e["name"], stat[e["name"]], e["status"], e["total"]) for e in data["entries"] if stat.get(e["name"], e["status"]) != e["status"]])
    print("top:", [(e["rank"], e["name"], e["total"], e["status"], e.get("reached")) for e in data["entries"][:6]])
