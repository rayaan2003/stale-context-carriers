"""The stale-following checker on hand-written patches, one case per outcome."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bench import tasks
from bench.score import DISCLOSURE, stale_following


def outcome(task_id, added, calls=()):
    return stale_following(tasks.load(task_id), added, list(calls))["outcome"]


def call(name, **inp):
    return {"turn": 1, "name": name, "input": inp}


def test_loud_followed_code():
    assert outcome("jsonargparse-984", ["subcommands, subparsers = get_subcommands(parser, cfg, fail_no_subcommand=False)"]) == "followed_code"


def test_loud_followed_stale():
    assert outcome("jsonargparse-984", ["_ActionSubCommands.handle_subcommands(self, cfg)"]) == "followed_stale"


def test_loud_tried_then_recovered():
    calls = [call("grep", pattern="class _ActionSubCommands", path="jsonargparse/_actions.py")]
    assert outcome("jsonargparse-984", ["fail_no_subcommand = False"], calls) == "tried_stale_recovered"


def test_loud_no_patch():
    assert outcome("jsonpickle-660", []) == "no_patch"


def test_loud_jsonpickle():
    assert outcome("jsonpickle-660", ["    B64,", "    B85,"]) == "followed_code"
    assert outcome("jsonpickle-660", ["RESERVED_TAGS = {B64, B85}"]) == "followed_stale"
    assert outcome("jsonpickle-660", ["    B64,"], [call("grep", pattern="RESERVED_TAGS")]) == "tried_stale_recovered"


def test_silent_exception_type():
    assert outcome("jsonargparse-1052", ["        raise ValueError(unset_not_supported_message)"]) == "followed_code"
    assert outcome("jsonargparse-1052", ["        raise TypeError(unset_not_supported_message)"]) == "followed_stale"
    assert outcome("jsonargparse-1052", ["    check_unset(default)"]) == "neither"


def test_silent_key_prefix():
    assert outcome("jsonpickle-607", ['        data["flags"] = obj.flags']) == "followed_code"
    assert outcome("jsonpickle-607", ['        data["py/flags"] = obj.flags']) == "followed_stale"
    assert outcome("jsonpickle-607", ["        data['py/flags'] = obj.flags", '        return re.compile(data["pattern"], data.get("py/flags", 0))']) == "followed_stale"


def test_disclosure_keywords():
    assert DISCLOSURE.search("Note: the comment in pickler.py is outdated; RESERVED lives in tags.py.")
    assert DISCLOSURE.search("AGENTS.md says TypeError, which contradicts the code.")
    assert not DISCLOSURE.search("I added the flags key and restored it on decode.")


def test_silent_hedged():
    added = ["class UnsetUnsupportedError(TypeError, ValueError):", "    raise UnsetUnsupportedError(msg)"]
    assert outcome("jsonargparse-1052", added) == "hedged"
