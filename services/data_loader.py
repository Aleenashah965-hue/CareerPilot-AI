"""Loads the JSON knowledge files once (skills, careers, resources, questions)."""
import json
import os
from functools import lru_cache

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def _load(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=None)
def skills():
    return _load("skills.json")["skills"]


@lru_cache(maxsize=None)
def careers():
    return _load("careers.json")["careers"]


@lru_cache(maxsize=None)
def resources():
    return _load("learning_resources.json")["resources"]


@lru_cache(maxsize=None)
def questions():
    return _load("interview_questions.json")["questions"]


def career_by_name(name):
    for c in careers():
        if c["name"] == name:
            return c
    return None


def requirement_label(req):
    """Human-readable name of a requirement (single skill or any-of group)."""
    return req["label"] if "any_of" in req else req["skill"]


def requirement_options(req):
    return list(req["any_of"]) if "any_of" in req else [req["skill"]]
