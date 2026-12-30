"""Refresh a fictional event guide without changing anyone's completed work."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents/skills/study-plan/scripts"
sys.path.insert(0, str(SCRIPTS))
from refresh_sources import apply, inspect, read_book, refresh
from revise_workbook import read_saved, report
from tutor_server import _render, save


class SourceRefreshTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.book = folder / "demo.private.html"
        self.target = folder / "copy.private.html"
        source = dict(id="rules", issuer="Fictional Club", title="Event guide", section="1",
                      scope="Practice events", url="https://example.org/guide", edition="1",
                      authority="controlling", checkedOn="2025-01-01", reviewOn="2099-01-01")
        claim = dict(id="limit", role="requirement", status="verified", statement="Use 30 seconds.",
                     applicability="Practice events", sourceIds=["rules"])
        task = dict(kind="answer", label="Limit", minutes=1, title="How long?",
                    objectiveId="time", claimIds=["limit"], prompt="Give the limit in seconds.",
                    answers=["30"], hint="Half a minute.", retry="Check the guide.", success="Right.")
        explain = dict(kind="practice", label="Explain", minutes=2, title="Retell",
                       objectiveId="clarity", claimIds=[], prompt="Explain your idea.",
                       criteria=["One main idea."], hint="Try a short sentence.")
        end = dict(kind="reflect", label="Review", minutes=1, title="Compare", claimIds=[],
                   prompt="What helped?", rubric="Name a useful change.")
        first = dict(readings=["rules", "background"], steps=[task, explain, end])
        second = dict(deepcopy(first), openingMinutes=1, review="Revisit.", advance="Apply.")
        sessions = [["Day 1", 4, 4, "Start", "Practice", "Explain"],
                    ["Day 2", 5, 5, "Continue", "Practice", "Explain"]]
        path = dict(name="Local", detail="Practice", goal="Brief a friend", omit="Formal events",
                    groups=[dict(title="Days", label="Days", sessions=sessions)], lessons=[first, second])
        self.course = dict(id="brief", facts=["Practice"], title="Brief", request="Learn",
                           question="When?", rhythm="Twice", limit=9, paths=[path], claims=[claim],
                           sources=[source, dict(source, id="background", section="2")], objectives=[
                               dict(id="time", label="Time", area="Rules", criterion="Recall the limit.",
                                    readings=["rules"]),
                               dict(id="clarity", label="Clarity", area="Voice", criterion="Speak clearly.")])
        entry = dict(step=2, unlocked=2, actual=4, finished="2025-01-01", self="ready",
                     notes="private notes", attempts=[dict(tries=[], criteria=[], ok=True,
                                                          hint=False, shown=False) for _ in range(3)])
        entry["attempts"][0]["tries"] = ["30"]
        entry["attempts"][1].update(criteria=[True], response="private response")
        self.progress = dict(id="brief", format=2, version=1, revision=7, active=0, page="result",
                             current=0, paths=[dict(week=0, profile=dict(goal="private profile"),
                                                    log=[entry, None])])
        self.page = _render(self.course, self.progress)
        self.book.write_bytes(self.page.encode())
        updated = deepcopy(second)
        updated.update(readings=["rules-b", "background"])
        updated["steps"][0].update(claimIds=["limit-b"], answers=["60"], hint="One minute.")
        self.change = dict(basis=inspect(self.page)["basis"],
                           retire=[dict(id="limit", issue="The second guide replaces the first.")],
                           sources=[dict(source, edition="2", id="rules-b", url="https://example.org/v2")],
                           claims=[dict(claim, id="limit-b", statement="Use 60 seconds.", sourceIds=["rules-b"])],
                           lessons=[dict(path=1, number=2, lesson=updated)])

    def test_cli_inspects_and_updates_a_new_private_copy(self):
        cmd = [sys.executable, "-B", str(SCRIPTS / "refresh_sources.py"), str(self.book)]
        preview = subprocess.check_output(cmd, text=True)
        self.assertNotIn("private", preview)
        self.assertEqual([x["number"] for x in json.loads(preview)["available"]], [2])
        change = self.book.with_suffix(".json")
        change.write_text(json.dumps(self.change), encoding="utf-8")
        subprocess.run(cmd + ["--apply", str(change), "--output", str(self.target)],
                       check=True, capture_output=True)
        self.assertEqual(self.book.read_bytes(), self.page.encode())
        course, state = read_saved(self.target.read_text(encoding="utf-8"))
        self.assertEqual((course["version"], state["version"], state["revision"]), (2, 2, 0))
        self.assertTrue(state["copy"])
        self.assertEqual(state["paths"], self.progress["paths"])
        self.assertEqual(course["sources"][:2], self.course["sources"])
        self.assertEqual(course["claimHistory"], self.course["claims"])
        self.assertEqual(course["claims"][0]["status"], "superseded")
        self.assertEqual(course["objectives"][0]["readings"], ["rules", "rules-b"])
        old, new = course["paths"][0]["lessons"]
        self.assertEqual(old, self.course["paths"][0]["lessons"][0])
        self.assertEqual(new["steps"][0]["answers"], ["60"])

    def test_new_source_does_not_bypass_question_checks(self):
        self.change["lessons"][0]["lesson"]["steps"][0]["prompt"] = "\u200b"
        with self.assertRaisesRegex(ValueError, "visible prompt"):
            apply(self.book, self.change, self.target)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.book.read_bytes(), self.page.encode())

    def test_retire_only_preserves_history_without_grading_the_old_limit(self):
        updated = refresh(self.page, dict(basis=self.change["basis"], retire=self.change["retire"]))
        course, progress = read_saved(updated)
        self.assertEqual(course["paths"], self.course["paths"])
        self.assertEqual(progress["paths"], self.progress["paths"])
        limit, clarity = report(course, progress)["history"][0]["checks"]
        self.assertTrue(limit["ungraded"])
        self.assertEqual(limit["status"], "unknown")
        self.assertEqual(clarity["status"], "reported")

    def test_initialized_private_book_can_retire_a_missing_claim_before_study(self):
        self.course["claims"][0].update(sourceIds=[], status="unverified", issue="Await a guide.")
        self.course["paths"][0]["lessons"][1]["readings"] = ["background"]
        blank = _render(self.course, None)
        preview = inspect(blank)
        self.assertEqual(len(preview["available"]), 2)
        updated = refresh(blank, dict(self.change, basis=preview["basis"]))
        course, state = read_book(updated)
        self.assertIsNone(state)
        self.assertEqual(course["version"], 2)
        self.assertEqual(course["claimHistory"][0]["issue"], "Await a guide.")
        self.assertEqual(course["claims"][0]["status"], "superseded")

    def test_rejects_stale_updates_partial_lessons_and_pregrading(self):
        changed = deepcopy(self.progress)
        changed["paths"][0]["log"][0]["notes"] = "New note."
        with self.assertRaisesRegex(ValueError, "Stale"):
            refresh(_render(self.course, changed), self.change)
        item, = self.change["lessons"]
        for change in (dict(item, number=1), dict(item, path=0), dict(item, number=True),
                       dict(item, lesson=dict(item["lesson"], tutor={})),
                       dict(item, lesson=dict(item["lesson"], openingMinutes=2))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                refresh(self.page, dict(self.change, lessons=[change]))
        changed["paths"][0]["log"][0]["finished"] = None
        page = _render(self.course, changed)
        with self.assertRaisesRegex(ValueError, "started"):
            refresh(page, dict(basis=inspect(page)["basis"], lessons=[dict(item, number=1)]))

    def test_source_and_claim_ids_are_append_only(self):
        for update in (dict(sources=self.course["sources"]), dict(claims=self.course["claims"]),
                       dict(retire=self.change["retire"] * 2), dict(progress={}), dict(basis="bad")):
            with self.subTest(change=update), self.assertRaises(ValueError):
                apply(self.book, dict(self.change, **update), self.target, in_place=True)
            self.assertFalse(self.target.exists())
            self.assertEqual(self.book.read_bytes(), self.page.encode())

    def test_cannot_drop_unrelated_coverage_or_strip_claims_from_a_replacement(self):
        for key in ("unrelated", "old-claim", "claim-free", "duplicate", "objective", "role"):
            update = deepcopy(self.change)
            unit = update["lessons"][0]["lesson"]
            if key == "unrelated":
                unit["readings"].remove("background")
            elif key == "old-claim":
                del update["retire"]
            elif key == "claim-free":
                unit["steps"][0]["claimIds"] = []
            elif key == "duplicate":
                unit["steps"][1]["minutes"] -= 1
                unit["steps"].insert(0, dict(unit["steps"][0], claimIds=[]))
            elif key == "role":
                update["claims"][0]["role"] = "reference"
            else:
                unit["steps"][1]["objectiveId"] = "time"
            with self.subTest(key=key), self.assertRaises(ValueError):
                refresh(self.page, update)

    def add_final_check(self):
        path = self.course["paths"][0]
        path["lessons"].append(deepcopy(path["lessons"][1]))
        path["groups"][0]["sessions"].append(["Day 3", 5, 5, "Finish", "Practice", "Explain"])
        self.course["limit"] += 5
        self.progress["paths"][0]["log"].append(None)

    def add_mock(self):
        self.add_final_check()
        unit = self.course["paths"][0]["lessons"][-1]
        unit["mock"] = dict(kind="interview", brief="Answer the event organizer.", followUps=[2])
        del unit["readings"]
        unit["steps"][0].update(claimIds=[], prompt="Two speakers get 12 seconds each. Total?",
                                answers=["24"], hint="Double 12.")
        unit["steps"][1]["criteria"] = ["I confirmed each speaking slot."]
        return unit

    def test_source_inspection_omits_unopened_mocks_and_preserves_them_on_refresh(self):
        unit = self.add_mock()
        for progress in (None, self.progress):
            with self.subTest(started=bool(progress)):
                page = _render(self.course, progress)
                preview = inspect(page)
                self.assertEqual([item["number"] for item in preview["available"]],
                                 [1, 2] if progress is None else [2])
                for secret in ("Two speakers", "Double 12", "I confirmed each speaking slot"):
                    self.assertNotIn(secret, json.dumps(preview))
                course, _ = read_book(refresh(page, dict(self.change, basis=preview["basis"])))
                self.assertEqual(course["paths"][0]["lessons"][2], unit)
                self.assertEqual(course["paths"][0]["lessons"][1]["steps"][0]["answers"], ["60"])

    def test_source_refresh_cannot_change_remove_or_create_a_mock(self):
        unit = self.add_mock()
        replacement = deepcopy(unit)
        replacement["steps"][0]["answers"] = ["99"]
        ordinary = {key: value for key, value in unit.items() if key != "mock"}
        for original, proposed in ((unit, replacement), (unit, ordinary), (ordinary, unit)):
            self.course["paths"][0]["lessons"][2] = original
            page = _render(self.course, self.progress)
            edit = dict(path=1, number=3, lesson=proposed)
            with self.subTest(before="mock" in original, after="mock" in proposed):
                with self.assertRaisesRegex(ValueError, "mock"):
                    refresh(page, dict(basis=inspect(page)["basis"], lessons=[edit]))

    def test_refresh_keeps_the_approved_activity_and_minutes(self):
        self.add_final_check()
        path = self.course["paths"][0]
        state = self.progress["paths"][0]
        state["scope"] = dict(version=1, deferred=[2])
        path["groups"][0]["sessions"][1][1:3] = [7, 7]
        self.course["limit"] += 2
        for unit in (path["lessons"][1], self.change["lessons"][0]["lesson"]):
            unit["steps"][0:0] = [dict(kind="trace", title=name, label=name, minutes=1,
                                       prompt="Follow the model.", claimIds=[], lines=[["A", "B", "C"]])
                                  for name in ("Audio", "Diagram")]
            unit["flex"] = dict(steps=[1], activity="Use a diagram.", tradeoff="Skip audio.")
        page = _render(self.course, self.progress)
        self.change["basis"] = inspect(page)["basis"]
        course, progress = read_book(refresh(page, self.change))
        self.assertEqual(progress["paths"][0]["scope"], state["scope"])
        self.assertEqual(report(course, progress)["restructuring"]["deferred"],
                         [dict(number=2, minutesSaved=1, tradeoff="Skip audio.")])
        self.assertEqual(course["paths"][0]["lessons"][1]["steps"][2]["claimIds"], ["limit-b"])
        for field in ("steps", "activity", "tradeoff", "content", "duration"):
            update = deepcopy(self.change)
            lesson = update["lessons"][0]["lesson"]
            if field == "content":
                lesson["steps"][:2] = reversed(lesson["steps"][:2])
            elif field == "duration":
                lesson["steps"][0]["minutes"] += 1
                lesson["steps"][3]["minutes"] -= 1
            else:
                lesson["flex"][field] = [2] if field == "steps" else "Skip the diagram."
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "defer"):
                refresh(page, update)

    def test_refresh_cannot_add_erase_or_change_a_tutor_recorded_tradeoff(self):
        self.add_final_check()
        prior = dict(minutesSaved=1, tradeoff="Skip audio.")
        self.course["paths"][0]["lessons"][1].update(revised=True, deferredActivity=prior)
        page = _render(self.course, self.progress)
        self.change["basis"] = inspect(page)["basis"]
        with self.assertRaisesRegex(ValueError, "defer"):
            refresh(page, self.change)
        replacement = self.change["lessons"][0]["lesson"]
        replacement["deferredActivity"] = dict(prior, minutesSaved=2)
        with self.assertRaisesRegex(ValueError, "defer"):
            refresh(page, self.change)
        replacement["deferredActivity"] = prior
        course, _ = read_book(refresh(page, self.change))
        self.assertEqual(course["paths"][0]["lessons"][1]["deferredActivity"], prior)
        self.change["basis"] = inspect(self.page)["basis"]
        with self.assertRaisesRegex(ValueError, "defer"):
            refresh(self.page, self.change)

    def test_in_place_backup_is_exact_and_old_tabs_cannot_save(self):
        original = b"\xef\xbb\xbf" + self.page.encode()
        self.book.write_bytes(original)
        apply(self.book, self.change, self.target, in_place=True)
        self.assertEqual(self.target.read_bytes(), original)
        _, state = read_saved(self.book.read_text(encoding="utf-8"))
        self.assertEqual((state["version"], state["revision"]), (2, 8))
        with self.assertRaisesRegex(ValueError, "Stale"):
            save(self.book, dict(version=1, revision=7, progress=self.progress))

    def test_repeated_checks_cannot_swap_disputed_and_verified_claims(self):
        second = self.course["paths"][0]["lessons"][1]
        self.course["claims"].append(dict(self.course["claims"][0], id="intro",
                                          statement="Introduction time", status="conflict",
                                          issue="Confirm the introduction limit."))
        second["steps"][1]["minutes"] -= 1
        second["steps"].insert(1, dict(second["steps"][0], title="Introduction",
                                       prompt="How long can the introduction be?",
                                       claimIds=["intro"]))
        page = _render(self.course, self.progress)
        replacement = deepcopy(second)
        change = dict(basis=inspect(page)["basis"],
                      lessons=[dict(path=1, number=2, lesson=replacement)])
        replacement["steps"][1]["prompt"] = "How much time is allowed to introduce yourself?"
        refresh(page, change)
        for swapped in (["limit"], []):
            replacement["steps"][1]["claimIds"] = swapped
            replacement["steps"][0]["claimIds"] = ["intro"]
            with self.subTest(swapped=swapped), self.assertRaises(ValueError):
                refresh(page, change)

    def test_existing_target_and_failed_update_never_destroy_work(self):
        self.target.write_bytes(b"before")
        for in_place in (False, True):
            with self.assertRaises(FileExistsError):
                apply(self.book, self.change, self.target, in_place=in_place)
            self.assertEqual(self.book.read_bytes(), self.page.encode())
            self.assertEqual(self.target.read_bytes(), b"before")
        self.target.unlink()
        with patch("refresh_sources.atomic_write", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                apply(self.book, self.change, self.target, in_place=True)
        self.assertEqual(self.book.read_bytes(), self.page.encode())
        self.assertEqual(self.target.read_bytes(), self.page.encode())


if __name__ == "__main__":
    unittest.main()
