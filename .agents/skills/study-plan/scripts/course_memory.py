"""Validate the learner's selected context for one destination path."""
import re

from build_workbook import TEACHING_METHODS, activity_groups, require
from diagnostics import SPACE


OUTCOMES = ("independent", "miss", "supported", "uncertain", "reported")
UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069\ud800-\udfff]")


def _line(value, limit):
    # Match JS trim() and the number of UTF-16 code units in a browser field.
    return (isinstance(value, str) and value and value == value.strip(SPACE)
            and not UNSAFE.search(value) and len(value.encode("utf-16-le")) <= 2 * limit)


def validate_memory(state, lessons):
    if "memory" not in state:
        return
    memory = state["memory"]
    require(isinstance(memory, dict) and set(memory) == {"version", "items"}
            and type(memory["version"]) is int and memory["version"] == 1
            and isinstance(memory["items"], list) and 1 <= len(memory["items"]) <= 20,
            "Invalid course memory")
    offered = {}
    for unit in lessons:
        for _, group in activity_groups(unit):
            for task in group:
                if "objectiveId" in task:
                    methods = offered.setdefault(task["objectiveId"], set())
                    methods.update(o["method"] for o in task.get("teaching", {}).get("options", []))

    mapped = set()
    items = memory["items"]
    for index, item in enumerate(items):
        require(isinstance(item, dict) and item not in items[:index],
                "Use distinct course memory items")
        kind = item.get("kind")
        if kind == "preference":
            require(set(item) == {"kind", "text"} and _line(item["text"], 500),
                    "Use one short line for an imported preference")
            continue
        target = item.get("target")
        require(isinstance(target, str) and (not target or target in offered),
                "Choose a skill on this path or use general tutor context")
        if kind == "method":
            require(set(item) == {"kind", "method", "target"} and item["method"] in TEACHING_METHODS,
                    "Unknown imported teaching method")
            if target:
                require(target not in mapped and item["method"] in offered[target],
                        "Choose one available imported teaching method per skill")
                mapped.add(target)
        else:
            require(kind == "evidence" and set(item) == {"kind", "label", "outcome", "target"}
                    and _line(item["label"], 120) and item["outcome"] in OUTCOMES,
                    "Invalid imported evidence summary")
