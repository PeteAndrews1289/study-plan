"""Verify eligibility and audit reports using fictional, offline source records."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents/skills/study-plan/scripts"
sys.path.insert(0, str(SCRIPTS))
from build_workbook import render, validate
from source_check import audit, claim_issues
from test_diagnostics import catalog_course

DAY = "2026-03-10"


def sample():
    """A timing dispute must leave communication practice available."""
    notice = dict(id="notice", title="Story event announcement", issuer="Fictional club",
                  section="Section 2", scope="Annual event", url="https://example.org/notice",
                  authority="controlling", edition="Spring 2026", checkedOn="2026-03-01",
                  effectiveOn="2026-03-02", reviewOn="2026-04-01")
    handout = dict(notice, id="handout", title="Participant handout", section="Page 1",
                   authority="primary", url="https://example.org/handout")
    limit = dict(id="limit", statement="How much time does the event allow?",
                 role="requirement", status="conflict", sourceIds=["notice", "handout"],
                 applicability="Spring event", issue="The handout says 60 seconds and the "
                 "notice says 30. Ask the organizer which applies.")
    timing = dict(kind="answer", label="Timing", title="Length", prompt="How many seconds?",
                  minutes=1, answers=["30"], hint="Read the notice.", retry="Look again.",
                  success="Yes.", objectiveId="duration", claimIds=["limit"])
    practice = dict(kind="practice", label="Explain", title="Clarity",
                    prompt="Tell a story.", hint="Pick a moment.", criteria=["I named a change."],
                    minutes=2, objectiveId="speak", claimIds=[])
    reflection = dict(kind="reflect", label="Reflect", title="Revisit", minutes=1,
                      prompt="What changed?", rubric="Name the change.", claimIds=[])
    lesson = dict(steps=[timing, practice, reflection], readings=["notice", "handout"])
    group = dict(label="Now", title="Story", sessions=[["Now", 4, 4, "Tell", "Speak", "Explain"]])
    path = dict(name="Telling", detail="Content", goal="Story", omit="Gestures",
                groups=[group], lessons=[lesson])
    return dict(id="event", title="A story", request="Help", question="Ready?",
                rhythm="One time", limit=4, facts=["Fictional"], paths=[path],
                objectives=[dict(id="duration", area="Rules", label="Time", criterion="Give seconds."),
                            dict(id="speak", area="Clarity", label="Speaking", criterion="Tell a story.")],
                sources=[notice, handout], claims=[limit])


def confirmed():
    course = sample()
    claim = course["claims"][0]
    claim.update(status="verified", statement="The permitted duration is 30 seconds.")
    del claim["issue"]
    return course


class SourceTests(unittest.TestCase):
    def test_conflict_affects_only_the_timing_task(self):
        course = sample()
        original = deepcopy(course)
        render(course)
        result = audit(course, DAY)
        self.assertEqual(result["blocked"], {"limit": course["claims"][0]["issue"]})
        self.assertEqual(result["affectedSteps"], [dict(path=1, lesson=1, group="steps", step=1,
                                                       kind="answer", claimIds=["limit"])])
        self.assertEqual(course, original)

    def test_all_unsettled_statuses_need_a_concrete_issue(self):
        for status in ("unverified", "conflict", "superseded", "out-of-scope"):
            course = sample()
            claim = course["claims"][0]
            claim["status"] = status
            with self.subTest(status=status):
                self.assertEqual(claim_issues(course, DAY), {"limit": claim["issue"]})
                del claim["issue"]
                with self.assertRaisesRegex(ValueError, "issue"):
                    validate(course)

    def test_missing_reference_can_be_reported_without_inventing_a_url(self):
        course = sample()
        del course["sources"]
        del course["paths"][0]["lessons"][0]["readings"]
        claim = course["claims"][0]
        claim.update(status="unverified", issue="Request the public event notice.", sourceIds=[])
        self.assertIn("limit", audit(course, DAY)["blocked"])
        claim.update(status="superseded", issue="See the new event notice.")
        self.assertIn("limit", audit(course, DAY)["blocked"])
        claim.update(status="verified")
        with self.assertRaisesRegex(ValueError, "issue"):
            validate(course)
        del claim["issue"]
        with self.assertRaisesRegex(ValueError, "sourceIds"):
            validate(course)

    def test_scope_and_authority_are_decided_per_claim(self):
        course = confirmed()
        first, second = course["sources"]
        first["authority"] = "primary"
        limit = course["claims"][0]
        course["claims"].extend([
            dict(limit, id="sample", role="supplement"),
            dict(limit, id="background", role="reference"),
        ])
        self.assertEqual(set(claim_issues(course, DAY)), {"sample", "limit"})
        first["authority"] = "controlling"
        self.assertEqual(set(claim_issues(course, DAY)), {"sample"})
        first["authority"] = second["authority"] = "secondary"
        second["issuer"] = " FICTIONAL   Club "
        self.assertIn("background", claim_issues(course, DAY))
        second["issuer"] = "Independent Review"
        self.assertEqual(set(claim_issues(course, DAY)), {"sample", "limit"})
        second["url"] = first["url"] + "#different-section"
        self.assertIn("background", claim_issues(course, DAY))

    def test_dates_apply_to_every_source_including_the_second(self):
        course = confirmed()
        original = course["sources"][1]
        for day, issue in [("2026-02-28", "future"), ("2026-03-01", "takes effect"),
                           ("2026-03-02", None), ("2026-03-31", None), ("2026-04-01", "Recheck")]:
            with self.subTest(day=day):
                result = audit(course, day)
                if issue:
                    self.assertIn(issue, result["blocked"]["limit"])
                    self.assertIn("handout", result["sourceIssues"])
                else:
                    self.assertFalse(result["blocked"])
                    self.assertFalse(result["sourceIssues"])
        original["reviewOn"] = DAY
        self.assertIn("handout", claim_issues(course, DAY)["limit"])

    def test_reject_malformed_dates_metadata_and_partial_migrations(self):
        for field, value in [("checkedOn", "2025-02-29"), ("reviewOn", "2026-03-01"),
                             ("reviewOn", "2025-03-01"), ("reviewOn", "20260401"),
                             ("effectiveOn", "2026-03-02T00:00:00Z"), ("effectiveOn", True),
                             ("edition", " "), ("authority", "trusted")]:
            course = sample()
            course["sources"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate(course)
        for field in ("claims", "objectives"):
            course = sample()
            del course[field]
            with self.assertRaises(ValueError):
                validate(course)
        legacy = catalog_course()
        legacy["paths"][0]["lessons"][0]["steps"][0]["claimIds"] = []
        with self.assertRaisesRegex(ValueError, "claimIds"):
            validate(legacy)

    def test_reject_unknown_duplicate_or_invalid_keys(self):
        for update in [dict(sourceIds=["notice", "notice"]), dict(sourceIds=["missing"]),
                       dict(id="bad id"), dict(role="official"), dict(status="trusted"),
                       dict(sourceIds=[{}]), dict(statement=""), dict(applicability="")]:
            course = sample()
            course["claims"][0].update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                validate(course)
        course = sample()
        course["claims"].append(course["claims"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate claim"):
            validate(course)
        for keys in [["limit", "limit"], ["absent"], [False], None, "limit"]:
            course = sample()
            course["paths"][0]["lessons"][0]["steps"][0]["claimIds"] = keys
            with self.subTest(keys=keys), self.assertRaisesRegex(ValueError, "claimIds"):
                validate(course)

    def test_reject_insecure_credentialed_and_malformed_links(self):
        for url in ("http://example.org", "https://user@example.org/", "https://example.org:999999/",
                    "https://example.org:bad/", "https://example.org/\x00path"):
            course = confirmed()
            course["sources"][0]["url"] = url
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate(course)

    def test_every_probe_and_route_requires_explicit_coverage_and_assigned_readings(self):
        course = catalog_course()
        course["objectives"][0].pop("readings")
        course.update(sources=sample()["sources"], claims=sample()["claims"])
        lesson = course["paths"][0]["lessons"][0]
        lesson["readings"] = ["notice", "handout"]
        d = lesson["diagnostic"]
        tasks = lesson["steps"] + d["probes"] + d["practice"]["steps"] + d["challenge"]["steps"]
        for task in tasks:
            task["claimIds"] = []
        validate(course)
        for task in tasks:
            del task["claimIds"]
            with self.assertRaisesRegex(ValueError, "claimIds"):
                validate(course)
            task["claimIds"] = ["limit"]
        result = audit(course, DAY)
        self.assertEqual(len(result["affectedSteps"]), len(tasks))
        lesson["readings"] = ["notice"]
        with self.assertRaisesRegex(ValueError, "readings"):
            validate(course)

    def test_without_claims_the_original_workbook_formats_still_load(self):
        self.assertEqual(audit(catalog_course(), DAY)["mode"], "legacy")
        course = json.loads((ROOT / "examples/drawing.json").read_text(encoding="utf-8"))
        self.assertEqual(audit(course, DAY)["mode"], "self-contained")
        self.assertEqual(claim_issues(course), {})


class AuditCommandTests(unittest.TestCase):
    def run_audit(self, name, content, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / name
            path.write_text(content, encoding="utf-8")
            return subprocess.run([sys.executable, "-B", str(SCRIPTS / "source_check.py"),
                                   str(path), "--as-of", DAY, *args], capture_output=True, text=True)

    def test_html_and_json_report_same_findings_without_attempts_or_private_data(self):
        course = sample()
        course["sources"][0]["extra"] = course["request"] = "private-sentinel"
        page = render(course).replace('type="application/json">null</script>',
                                      'type="application/json">{"memo":"private-sentinel"}</script>')
        plain = self.run_audit("course.json", json.dumps(course))
        html = self.run_audit("copy.private.html", page, "--strict")
        self.assertEqual((plain.returncode, html.returncode), (0, 1))
        self.assertEqual(json.loads(plain.stdout), json.loads(html.stdout))
        self.assertNotIn("private-sentinel", html.stdout)
        self.assertIn("https://example.org/notice", html.stdout)
        self.assertIn("2026-04-01", html.stdout)

    def test_strict_distinguishes_legacy_clean_and_invalid_input(self):
        for course, code in [(confirmed(), 0), (catalog_course(), 1), ({}, 2)]:
            output = self.run_audit("input.json", json.dumps(course), "--strict")
            self.assertEqual(output.returncode, code, output.stderr)


if __name__ == "__main__":
    unittest.main()
