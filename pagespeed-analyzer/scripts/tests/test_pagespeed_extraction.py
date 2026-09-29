import json
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pagespeed_analyzer as psa  # noqa: E402


FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "pagespeed_fixture.json"


class PageSpeedExtractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw_payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_extract_category_scores_sorted_and_ratings(self) -> None:
        scores = psa.extract_category_scores(self.raw_payload)
        self.assertEqual([s["id"] for s in scores], sorted([s["id"] for s in scores]))

        by_id = {item["id"]: item for item in scores}
        self.assertEqual(by_id["performance"]["score"], 0.81)
        self.assertEqual(by_id["performance"]["rating"], "needs-improvement")
        self.assertEqual(by_id["best-practices"]["rating"], "good")
        self.assertEqual(by_id["seo"]["rating"], "needs-improvement")

    def test_extract_key_metrics_contains_core_metrics(self) -> None:
        metrics = psa.extract_key_metrics(self.raw_payload)
        self.assertIn("First Contentful Paint", metrics)
        self.assertIn("Total Blocking Time", metrics)
        self.assertEqual(metrics["First Contentful Paint"]["numericValue"], 1200)
        self.assertEqual(metrics["Total Blocking Time"]["displayValue"], "180 ms")

    def test_extract_problematic_audits_includes_expected_findings(self) -> None:
        problems = psa.extract_problematic_audits(self.raw_payload)
        ids = [item["id"] for item in problems]

        self.assertIn("meta-description", ids)
        self.assertIn("render-blocking-resources", ids)
        self.assertIn("unused-javascript", ids)
        self.assertIn("server-response-time", ids)
        self.assertNotIn("is-on-https", ids)

    def test_extract_issues_by_category_groups_findings(self) -> None:
        grouped = psa.extract_issues_by_category(self.raw_payload, threshold=0.9)

        perf_issue_ids = [item["id"] for item in grouped["performance"]["issues"]]
        seo_issue_ids = [item["id"] for item in grouped["seo"]["issues"]]

        self.assertIn("render-blocking-resources", perf_issue_ids)
        self.assertIn("server-response-time", perf_issue_ids)
        self.assertIn("meta-description", seo_issue_ids)
        self.assertIn("link-text", seo_issue_ids)
        self.assertEqual(grouped["accessibility"]["issues"], [])

    def test_extract_pinpoint_evidence_aggregates_tables(self) -> None:
        pinpoint = psa.extract_pinpoint_evidence(self.raw_payload, limit=3)

        self.assertEqual(pinpoint["slowestRequests"][0]["url"], "https://example.com/img/hero.jpg")
        self.assertEqual(pinpoint["renderBlocking"][0]["url"], "https://example.com/style.css")
        self.assertEqual(pinpoint["unusedJavaScript"][0]["url"], "https://example.com/main.js")
        self.assertEqual(pinpoint["imageDelivery"][0]["selector"], "img.hero")

        top_long_task_url = pinpoint["longTasks"]["topUrls"][0]
        self.assertEqual(top_long_task_url["url"], "https://example.com/main.js")
        self.assertEqual(top_long_task_url["count"], 2)
        self.assertAlmostEqual(top_long_task_url["totalDurationMs"], 220.0)

        top_treemap = pinpoint["scriptTreemap"]["topUnusedBytes"][0]
        self.assertEqual(top_treemap["name"], "main.js")
        self.assertEqual(top_treemap["unusedBytes"], 90000.0)

    def test_build_summary_and_analysis_payloads(self) -> None:
        summary = psa.build_summary_payload(self.raw_payload, strategy="mobile")
        analysis = psa.build_analysis_payload(self.raw_payload, strategy="mobile")

        self.assertEqual(summary["strategy"], "mobile")
        self.assertEqual(summary["finalUrl"], "https://example.com/")
        self.assertIn("keyMetrics", summary)
        self.assertIn("pinpoint", analysis)
        weak_ids = {item["id"] for item in analysis["weakCategories"]}
        self.assertEqual(weak_ids, {"performance", "seo"})


if __name__ == "__main__":
    unittest.main()
