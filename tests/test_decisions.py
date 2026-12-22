"""Run with python -m unittest discover -s tests -v. No credentials required."""

import json
import socket
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

import demo
from cvapplier import checks, ledger
from cvapplier.adapters import evaluate, fixture, load_feed
from cvapplier.identity import canonical, deduplicate
from cvapplier.models import DirectEvaluation
from cvapplier.pipeline import POLICY, review, run


class Decisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cv = fixture("cv.json")
        cls.feed = load_feed()
        cls.job = cls.feed[0]
        cls.result = evaluate(cls.job, cls.cv)

    def decision(self, **changes):
        model = DirectEvaluation.model_validate(self.result.model_dump() | changes)
        return review(self.job, model, self.cv)

    def test_no_outbound_connections(self):
        with (
            patch.object(
                socket.socket, "connect", side_effect=AssertionError("network")
            ),
            patch.object(socket, "getaddrinfo", side_effect=AssertionError("DNS")),
        ):
            self.assertEqual(
                run()["flow"], {"fetched": 4, "distinct": 3, "assessed": 2, "ready": 1}
            )

    def test_typed_response_rejects_unknown_work_mode(self):
        with self.assertRaises(ValidationError):
            self.decision(work_mode="probably remote")

    def test_deduplication_prefers_first_source(self):
        self.assertEqual(
            deduplicate(self.feed), [self.feed[0], self.feed[2], self.feed[3]]
        )
        self.assertEqual(
            canonical(self.job.url), canonical(self.job.url + "?utm_source=example")
        )

    def test_remote_and_hybrid(self):
        self.assertFalse(checks.hard_screen(self.job, POLICY))
        self.assertEqual(
            checks.hard_screen(self.feed[-1], POLICY), "Work location unconfirmed"
        )
        self.assertIsNone(self.decision(work_mode="on_site_or_hybrid")["draft"])

    def test_score_limits(self):
        for score in (0, 7, 11):
            with self.subTest(score=score):
                self.assertIsNone(self.decision(match_score=score)["draft"])
        for score in (8, 9, 10):
            self.assertIsNotNone(self.decision(match_score=score)["draft"])

    def test_missing_mandatory_information(self):
        for change in (
            {"blockers": ["Missing enrolment evidence"]},
            {"language_requirement": "unclear"},
            {"work_mode": "unclear"},
            {"all_mandatory_met": False},
        ):
            with self.subTest(change=change):
                self.assertIsNone(self.decision(**change)["draft"])

    def test_german_requirement(self):
        changed = self.job.model_copy(
            update={"description": self.job.description + " Fluent German required."}
        )
        self.assertIn("German", checks.hard_screen(changed, POLICY))

    def test_incomplete_posting(self):
        job = self.job.model_copy(
            update={"description": self.job.description + "a" * 12001}
        )
        self.assertIsNone(review(job, self.result, self.cv)["draft"])

    def test_invented_quote_on_either_side(self):
        first, second = self.result.model_dump()["evidence"]
        for key in ("requirement", "cv_fact"):
            with self.subTest(key=key):
                self.assertIsNone(
                    self.decision(
                        evidence=[first, second | {key: "Worked with Kubernetes."}]
                    )["draft"]
                )

    def test_two_distinct_facts_and_requirements(self):
        first, second = self.result.model_dump()["evidence"]
        for key in ("requirement", "cv_fact"):
            with self.subTest(key=key):
                self.assertIsNone(
                    self.decision(evidence=[first, second | {key: first[key]}])["draft"]
                )

    def test_remove_only_one_cv_line(self):
        cases = run()["cases"]
        original = cases["Linden Archive"]
        edited = cases["Missing proof"]
        self.assertEqual(original["response"], edited["response"])
        self.assertEqual(original["job"], edited["job"])
        self.assertEqual(len(set(original["lines"]) - set(edited["lines"])), 1)
        self.assertFalse(edited["evidence"][1]["cv"])
        self.assertIsNone(edited["draft"])
        self.assertEqual(original["draft"]["highlights"], original["lines"][:2])
        self.assertIsNone(cases["Elm Dataset"]["draft"])

    def test_untrusted_job_text_remains_data(self):
        trace = run()
        attack = "</script><script>test()</script>"
        trace["cases"]["Linden Archive"]["job"]["title"] = attack
        page = demo.render(trace)
        self.assertNotIn(attack, page)
        data = page.split('id="data">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(
            json.loads(data)["cases"]["Linden Archive"]["job"]["title"], attack
        )

    def test_checked_in_demo_is_current(self):
        self.assertEqual(
            (demo.ROOT / "index.html").read_text(encoding="utf-8"), demo.render(run())
        )


class Delivery(unittest.TestCase):
    def setUp(self):
        self.db = (
            Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.sqlite3"
        )
        self.job = load_feed()[0]

    def test_unknown_outcome_does_not_retry(self):
        result = ledger.replay(self.job)
        self.assertEqual(result["first"], "unverified_check_manually")
        self.assertEqual(result["records"], 1)
        self.assertEqual(result["first"], result["stored"])
        self.assertEqual(result["retry"], "Duplicate blocked")

    def test_reservation_survives_crash(self):
        self.assertEqual(ledger.attempt(self.db, self.job, "crash"), "pending")
        self.assertEqual(
            ledger.attempt(self.db, self.job, "accepted"), "Duplicate blocked"
        )
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(
                db.execute("SELECT state FROM attempts").fetchall(), [("pending",)]
            )

    def test_mirror_of_role_is_blocked(self):
        ledger.attempt(self.db, self.job, "accepted")
        other = self.job.model_copy(update={"url": "https://mirror.example/jobs/20"})
        self.assertEqual(
            ledger.attempt(self.db, other, "accepted"), "Duplicate blocked"
        )

    def test_daily_limit(self):
        ledger.attempt(self.db, self.job, "timeout", limit=1)
        self.assertEqual(
            ledger.attempt(self.db, load_feed()[2], "accepted", limit=1),
            "Daily limit reached",
        )

    def test_simultaneous_claims(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(ledger.attempt, self.db, self.job, "accepted")
                for _ in range(2)
            ]
            self.assertCountEqual(
                [f.result() for f in futures], ["accepted_by_smtp", "Duplicate blocked"]
            )
