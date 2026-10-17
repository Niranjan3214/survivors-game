"""Profile, settings, meta-progression and high-score persistence (local only, no personal data)."""
import json
import os

from .device import IS_ANDROID, save_dir

DEFAULTS = {"name": "", "quality": "auto", "volume": 0.6, "show_fps": False, "fullscreen": False,
            "shake": True, "haptics": True, "coins": 0, "shop": {}, "tutorial": True,
            "best_wave": {}, "runs": 0, "touch": IS_ANDROID}


def _path(name):
    return os.path.join(save_dir(), name)


def _load(name, default):
    try:
        with open(_path(name), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _save(name, data):
    tmp = _path(name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1)
        os.replace(tmp, _path(name))  # atomic: never leaves a half-written save
    except OSError:
        pass


def load_profile():
    prof = {**DEFAULTS, **_load("profile.json", {})}
    prof.pop("email", None)
    return prof


def save_profile(profile):
    _save("profile.json", profile)


def load_scores():
    return _load("highscores.json", [])


def add_score(entry):
    scores = sorted(load_scores() + [entry], key=lambda s: -s["score"])[:8]
    _save("highscores.json", scores)
    return scores
