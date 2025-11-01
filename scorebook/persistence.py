import json
from .models import Match


def save_match_to_file(match: Match, path: str):
    with open(path, "w", encoding="utf-8") as f:
        f.write(match.to_json())


def load_match_from_file(path: str) -> Match:
    with open(path, "r", encoding="utf-8") as f:
        data = f.read()
    return Match.from_json(data)
