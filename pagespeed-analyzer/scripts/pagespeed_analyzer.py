"""Self-contained PSI client; see ../SKILL.md for scope and security guidance."""

import argparse
import datetime as _dt
import json
import os
import re
import sys
import time
import math
import ipaddress
import uuid
from urllib.parse import urlsplit, quote
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Dict, List

try:
    import requests
except ImportError as exc:  # pragma: no cover - guard for missing dependency
    print("Missing dependency 'requests'. Install it with: pip install requests", file=sys.stderr)
    raise SystemExit(1) from exc

# Canonical endpoint from the PSI REST reference.
API_ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
DEFAULT_CATEGORIES = ["performance", "accessibility", "best-practices", "seo"]
CATEGORY_THRESHOLDS = {
    "performance": 0.90,
    "accessibility": 0.90,
    "best-practices": 0.90,
    "seo": 0.90,
}

RETRYABLE_HTTP_STATUS_CODES = {429, 500, 502, 503, 504}


class AnalyzerError(Exception):
    """A safe diagnostic that never contains request URLs or response bodies."""


def redact(value, secrets=()):
    """Remove selected credentials (including encoded forms) before any output."""
    if isinstance(value, dict):
        return {redact(k, secrets): redact(v, secrets) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, secrets) for v in value]
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, '[REDACTED]').replace(quote(secret, safe=''), '[REDACTED]')
        value = re.sub(r'(?i)([?&](?:key|api_key|apikey|token|access_token)=)[^&\s"<>]+', r'\1[REDACTED]', value)
        # Do not emit terminal control sequences from untrusted page text.
        value = re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', '', value)
    return value


def slugify(value: str) -> str:
    """Create a filesystem-friendly slug from a URL or identifier."""
    value = value.lower()
    value = re.sub(r"https?://", "", value)
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or "site"


def get_api_key(env_var: str) -> str:
    """Fetch API key from environment.

    Supports a single env var name or a comma-separated list (first match wins).
    """
    candidates = [v.strip() for v in env_var.split(",") if v.strip()]
    for name in candidates:
        api_key = os.getenv(name)
        if api_key:
            return api_key

    return ""


def build_params(
    url: str,
    strategy: str,
    categories: List[str],
    locale: str | None = None,
    utm_source: str | None = None,
    utm_campaign: str | None = None,
) -> Dict[str, Any]:
    params = {
        "url": url,
        "strategy": strategy,
        "category": categories,
    }
    if locale:
        params["locale"] = locale
    if utm_source:
        params["utm_source"] = utm_source
    if utm_campaign:
        params["utm_campaign"] = utm_campaign
    return params


def is_retryable_status_code(status_code: int | None) -> bool:
    return isinstance(status_code, int) and status_code in RETRYABLE_HTTP_STATUS_CODES


def retry_backoff_seconds(attempt_number: int, base_seconds: float, max_seconds: float) -> float:
    """Return exponential backoff delay in seconds for a retry attempt.

    attempt_number is 1-based for retries (first retry -> base_seconds).
    """
    if attempt_number < 1:
        attempt_number = 1
    base = max(0.0, float(base_seconds))
    cap = max(0.0, float(max_seconds))
    if cap == 0.0 or base == 0.0:
        return 0.0
    delay = base * (2 ** (attempt_number - 1))
    return min(delay, cap)


def run_pagespeed(
    url: str, strategy: str, api_key: str, categories: List[str],
    locale=None, utm_source=None, utm_campaign=None, max_retries=3,
    retry_backoff_base_seconds=1.0, retry_backoff_max_seconds=8.0,
    timeout=120.0,
) -> Dict[str, Any]:
    params = build_params(url, strategy, categories, locale, utm_source, utm_campaign)
    if api_key:
        params["key"] = api_key
    total_attempts = max_retries + 1
    for attempt in range(1, total_attempts + 1):
        retry_after = None
        try:
            # Never follow a redirect carrying credentials to another endpoint.
            resp = requests.get(API_ENDPOINT, params=params, timeout=timeout, allow_redirects=False)
        except requests.RequestException:
            failure = "Network error contacting PageSpeed API (check connectivity/TLS/timeout)."
            retryable = True
        else:
            try:
                status = resp.status_code
                if status == 200:
                    try:
                        payload = resp.json()
                    except ValueError:
                        raise AnalyzerError("PageSpeed API returned invalid JSON.") from None
                    if not isinstance(payload, dict):
                        raise AnalyzerError("PageSpeed API returned an unexpected JSON structure.")
                    if payload.get("error"):
                        raise AnalyzerError("PageSpeed API returned an error envelope.")
                    return redact(payload, (api_key,))
                retryable = is_retryable_status_code(status)
                hints = {400: "Check URL, locale and categories.", 401: "Check API key.",
                         403: "Check API enablement, key restrictions and quota.",
                         429: "Quota/rate limit hit; check quota or retry later."}
                failure = f"PageSpeed API HTTP {status}. " + hints.get(status, "Request failed.")
                header = resp.headers.get("Retry-After")
                if isinstance(header, str):
                    try:
                        retry_after = max(0.0, float(header))
                    except ValueError:
                        try:
                            retry_after = max(0.0, (parsedate_to_datetime(header) - _dt.datetime.now(_dt.timezone.utc)).total_seconds())
                        except (ValueError, TypeError, OverflowError):
                            pass
            finally:
                resp.close()
        if not retryable or attempt == total_attempts:
            raise AnalyzerError(f"{failure} Stopped after {attempt} attempt(s).") from None
        wait = retry_backoff_seconds(attempt, retry_backoff_base_seconds, retry_backoff_max_seconds)
        if retry_after is not None and math.isfinite(retry_after):
            if retry_after > retry_backoff_max_seconds:
                raise AnalyzerError(f"{failure} Server requested a longer wait than the configured cap; retry later.")
            wait = max(wait, retry_after)
        print(f"{strategy}: retry {attempt}/{max_retries} in {wait:.2f}s.", file=sys.stderr)
        time.sleep(wait)
    raise AnalyzerError("PageSpeed request did not complete.")


def save_json(payload: Dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def rating_from_score(score: float) -> str:
    if score >= 0.90:
        return "good"
    if score >= 0.50:
        return "needs-improvement"
    return "poor"


def extract_category_scores(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    categories = result.get("lighthouseResult", {}).get("categories", {})
    out: List[Dict[str, Any]] = []
    for cid, category in categories.items():
        score = category.get("score")
        if score is None:
            continue
        out.append(
            {
                "id": cid,
                "title": category.get("title", cid.title()),
                "score": round(score, 3),
                "rating": rating_from_score(score),
            }
        )
    return sorted(out, key=lambda c: c["id"])


def extract_key_metrics(result: Dict[str, Any]) -> Dict[str, Any]:
    audits = result.get("lighthouseResult", {}).get("audits", {})
    keys = {
        "first-contentful-paint": "First Contentful Paint",
        "largest-contentful-paint": "Largest Contentful Paint",
        "speed-index": "Speed Index",
        "total-blocking-time": "Total Blocking Time",
        "interactive": "Time to Interactive",
        "cumulative-layout-shift": "Cumulative Layout Shift",
    }
    metrics: Dict[str, Any] = {}
    for audit_id, label in keys.items():
        audit = audits.get(audit_id, {})
        if not audit:
            continue
        metrics[label] = {
            "score": audit.get("score"),
            "displayValue": audit.get("displayValue"),
            "numericValue": audit.get("numericValue"),
            "numericUnit": audit.get("numericUnit"),
        }
    return metrics


def _get_audit(result: Dict[str, Any], audit_id: str) -> Dict[str, Any]:
    return result.get("lighthouseResult", {}).get("audits", {}).get(audit_id, {}) or {}


def _get_audit_details(result: Dict[str, Any], audit_id: str) -> Dict[str, Any]:
    audit = _get_audit(result, audit_id)
    details = audit.get("details")
    return details if isinstance(details, dict) else {}


def extract_network_requests(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    details = _get_audit_details(result, "network-requests")
    items = details.get("items")
    out = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        start, end = item.get("networkRequestTime"), item.get("networkEndTime")
        duration = end - start if all(isinstance(v, (int, float)) and math.isfinite(v) for v in (start, end)) and end >= start else None
        out.append({**item, "networkDurationMs": duration})
    return out


def index_network_requests_by_url(requests_list: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Index requests by URL.

    If a URL appears multiple times, keep the entry with the longest measured network duration.
    """
    out: Dict[str, Dict[str, Any]] = {}
    for req in requests_list:
        url = req.get("url")
        if not isinstance(url, str) or not url:
            continue
        prev = out.get(url)
        prev_time = prev.get("networkDurationMs") or 0 if isinstance(prev, dict) else 0
        this_time = req.get("networkDurationMs", 0)
        if not isinstance(this_time, (int, float)):
            this_time = 0
        if prev is None or this_time >= prev_time:
            out[url] = req
    return out


def _pick_top(items: List[Dict[str, Any]], key: str, limit: int = 10) -> List[Dict[str, Any]]:
    def k(x: Dict[str, Any]) -> float:
        v = x.get(key)
        return float(v) if isinstance(v, (int, float)) else 0.0

    return sorted(items, key=k, reverse=True)[:limit]


def extract_pinpoint_evidence(result: Dict[str, Any], limit: int = 10) -> Dict[str, Any]:
    """Extract evidence-heavy findings with URLs/bytes/timings from PSI/Lighthouse audits."""
    requests_list = extract_network_requests(result)
    by_url = index_network_requests_by_url(requests_list)

    def enrich_url(url: str) -> Dict[str, Any]:
        req = by_url.get(url) or {}
        return {
            "url": url,
            "resourceType": req.get("resourceType"),
            "mimeType": req.get("mimeType"),
            "statusCode": req.get("statusCode"),
            "networkDurationMs": req.get("networkDurationMs"),
            "transferSizeBytes": req.get("transferSize"),
            "resourceSizeBytes": req.get("resourceSize"),
        }

    # 1) Slow/large requests directly from network table
    slowest_requests = []
    for req in _pick_top([r for r in requests_list if r.get("networkDurationMs") is not None], "networkDurationMs", limit=limit):
        slowest_requests.append(
            {
                "url": req.get("url"),
                "resourceType": req.get("resourceType"),
                "mimeType": req.get("mimeType"),
                "statusCode": req.get("statusCode"),
                "networkDurationMs": req.get("networkDurationMs"),
                "transferSizeBytes": req.get("transferSize"),
                "resourceSizeBytes": req.get("resourceSize"),
            }
        )

    largest_payloads = []
    for req in _pick_top(requests_list, "transferSize", limit=limit):
        largest_payloads.append(
            {
                "url": req.get("url"),
                "resourceType": req.get("resourceType"),
                "mimeType": req.get("mimeType"),
                "statusCode": req.get("statusCode"),
                "transferSizeBytes": req.get("transferSize"),
                "resourceSizeBytes": req.get("resourceSize"),
                "networkDurationMs": req.get("networkDurationMs"),
            }
        )

    # 2) Render-blocking list (insight audit)
    render_blocking_items = []
    rb = _get_audit_details(result, "render-blocking-insight") or _get_audit_details(result, "render-blocking-resources")
    for item in (rb.get("items") if isinstance(rb.get("items"), list) else []):
        url = item.get("url")
        if not isinstance(url, str) or not url:
            continue
        render_blocking_items.append(
            {
                **enrich_url(url),
                "durationMs": item.get("wastedMs"),
                "totalBytes": item.get("totalBytes"),
            }
        )
    render_blocking_items = _pick_top(render_blocking_items, "durationMs", limit=limit)

    # 3) Unused JS (opportunity audit)
    unused_js_items = []
    uj = _get_audit_details(result, "unused-javascript")
    for item in (uj.get("items") if isinstance(uj.get("items"), list) else []):
        url = item.get("url")
        if not isinstance(url, str) or not url:
            continue
        unused_js_items.append(
            {
                **enrich_url(url),
                "totalBytes": item.get("totalBytes"),
                "wastedBytes": item.get("wastedBytes"),
                "wastedPercent": item.get("wastedPercent"),
            }
        )
    unused_js_items = _pick_top(unused_js_items, "wastedBytes", limit=limit)

    # 4) Image delivery (insight audit) with node + reasons
    image_delivery_items = []
    im = _get_audit_details(result, "image-delivery-insight") or _get_audit_details(result, "uses-optimized-images")
    for item in (im.get("items") if isinstance(im.get("items"), list) else []):
        url = item.get("url")
        if not isinstance(url, str) or not url:
            continue
        reasons: List[str] = []
        sub = item.get("subItems")
        if isinstance(sub, dict) and isinstance(sub.get("items"), list):
            for sub_item in sub.get("items"):
                reason = sub_item.get("reason")
                if isinstance(reason, str) and reason:
                    reasons.append(reason)

        node = item.get("node") if isinstance(item.get("node"), dict) else {}
        image_delivery_items.append(
            {
                **enrich_url(url),
                "resourceSizeBytes": item.get("totalBytes"),
                "wastedBytes": item.get("wastedBytes"),
                "selector": node.get("selector"),
                "snippet": node.get("snippet"),
                "nodeLabel": node.get("nodeLabel"),
                "reasons": reasons[:3],
            }
        )
    image_delivery_items = _pick_top(image_delivery_items, "wastedBytes", limit=limit)

    # 5) Enormous payload list (audit is not the network table)
    huge_payloads = []
    tbw = _get_audit_details(result, "total-byte-weight")
    for item in (tbw.get("items") if isinstance(tbw.get("items"), list) else []):
        url = item.get("url")
        if not isinstance(url, str) or not url:
            continue
        huge_payloads.append({**enrich_url(url), "totalBytes": item.get("totalBytes")})
    huge_payloads = _pick_top(huge_payloads, "totalBytes", limit=limit)

    # 6) Main-thread work breakdown (how CPU time is spent)
    main_thread_breakdown = {
        "totalMs": None,
        "items": [],
    }
    mt_audit = _get_audit(result, "mainthread-work-breakdown")
    mt_details = mt_audit.get("details") if isinstance(mt_audit.get("details"), dict) else {}
    mt_items = mt_details.get("items") if isinstance(mt_details.get("items"), list) else []
    mt_out: List[Dict[str, Any]] = []
    for item in mt_items:
        label = item.get("groupLabel")
        duration = item.get("duration")
        if not isinstance(label, str) or not label:
            continue
        if not isinstance(duration, (int, float)):
            continue
        mt_out.append({"category": label, "durationMs": duration})
    mt_out = _pick_top(mt_out, "durationMs", limit=limit)
    total_ms = mt_audit.get("numericValue")
    main_thread_breakdown["totalMs"] = total_ms if isinstance(total_ms, (int, float)) else None
    main_thread_breakdown["items"] = mt_out

    # 7) JS bootup time (per-script CPU cost)
    bootup_items = []
    bt = _get_audit_details(result, "bootup-time")
    for item in (bt.get("items") if isinstance(bt.get("items"), list) else []):
        url = item.get("url")
        if not isinstance(url, str) or not url:
            continue
        bootup_items.append(
            {
                **enrich_url(url),
                "totalCpuMs": item.get("total"),
                "scriptingMs": item.get("scripting"),
                "scriptParseCompileMs": item.get("scriptParseCompile"),
            }
        )
    bootup_items = _pick_top(bootup_items, "totalCpuMs", limit=limit)

    # 8) Long tasks (main-thread tasks > 50ms)
    long_tasks = {
        "longestTasks": [],
        "topUrls": [],
    }
    lt = _get_audit_details(result, "long-tasks")
    lt_items = lt.get("items") if isinstance(lt.get("items"), list) else []
    longest: List[Dict[str, Any]] = []
    by_task_url: Dict[str, Dict[str, Any]] = {}
    for item in lt_items:
        url = item.get("url")
        duration = item.get("duration")
        start_time = item.get("startTime")
        if not isinstance(url, str) or not url:
            continue
        if not isinstance(duration, (int, float)):
            continue

        longest.append({"url": url, "durationMs": duration, "startTimeMs": start_time})

        agg = by_task_url.get(url)
        if agg is None:
            agg = {**enrich_url(url), "count": 0, "totalDurationMs": 0.0, "maxDurationMs": 0.0}
            by_task_url[url] = agg

        agg["count"] += 1
        agg["totalDurationMs"] += float(duration)
        agg["maxDurationMs"] = max(float(agg.get("maxDurationMs") or 0.0), float(duration))

    longest = _pick_top(longest, "durationMs", limit=limit)
    url_agg_list = list(by_task_url.values())
    url_agg_list = _pick_top(url_agg_list, "totalDurationMs", limit=limit)
    long_tasks["longestTasks"] = longest
    long_tasks["topUrls"] = url_agg_list

    # 9) Script treemap (resource bytes + unused bytes per JS file)
    script_treemap = {
        "topUnusedBytes": [],
        "topResourceBytes": [],
    }
    st = _get_audit_details(result, "script-treemap-data")
    st_nodes = st.get("nodes") if isinstance(st.get("nodes"), list) else []
    by_name: Dict[str, Dict[str, Any]] = {}
    for node in st_nodes:
        name = node.get("name")
        if not isinstance(name, str) or not name:
            continue

        resource_bytes = node.get("resourceBytes")
        encoded_bytes = node.get("encodedBytes")
        unused_bytes = node.get("unusedBytes")

        rb = float(resource_bytes) if isinstance(resource_bytes, (int, float)) else 0.0
        eb = float(encoded_bytes) if isinstance(encoded_bytes, (int, float)) else 0.0
        ub = float(unused_bytes) if isinstance(unused_bytes, (int, float)) else 0.0

        existing = by_name.get(name)
        if existing is None:
            existing = {"name": name, "resourceBytes": rb, "encodedBytes": eb, "unusedBytes": ub}
            by_name[name] = existing
        else:
            existing["resourceBytes"] = max(float(existing.get("resourceBytes") or 0.0), rb)
            existing["encodedBytes"] = max(float(existing.get("encodedBytes") or 0.0), eb)
            existing["unusedBytes"] = max(float(existing.get("unusedBytes") or 0.0), ub)

    treemap_items: List[Dict[str, Any]] = []
    for entry in by_name.values():
        rb = float(entry.get("resourceBytes") or 0.0)
        ub = float(entry.get("unusedBytes") or 0.0)
        unused_pct = (ub / rb * 100.0) if rb > 0 else None
        treemap_items.append(
            {
                "name": entry.get("name"),
                "resourceBytes": entry.get("resourceBytes"),
                "encodedBytes": entry.get("encodedBytes"),
                "unusedBytes": entry.get("unusedBytes"),
                "unusedPercent": unused_pct,
            }
        )

    script_treemap["topUnusedBytes"] = _pick_top(treemap_items, "unusedBytes", limit=limit)
    script_treemap["topResourceBytes"] = _pick_top(treemap_items, "resourceBytes", limit=limit)

    return {
        "slowestRequests": slowest_requests,
        "largestTransfers": largest_payloads,
        "renderBlocking": render_blocking_items,
        "unusedJavaScript": unused_js_items,
        "imageDelivery": image_delivery_items,
        "hugePayloads": huge_payloads,
        "mainThreadWork": main_thread_breakdown,
        "jsBootupTime": bootup_items,
        "longTasks": long_tasks,
        "scriptTreemap": script_treemap,
    }


def extract_problematic_audits(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    audits = result.get("lighthouseResult", {}).get("audits", {})
    problems: List[Dict[str, Any]] = []

    for audit_id, audit in audits.items():
        score = audit.get("score")
        mode = audit.get("scoreDisplayMode")
        if mode in {"not_applicable", "notApplicable", "manual", "informative"}:
            continue
        details = audit.get("details") if isinstance(audit.get("details"), dict) else {}
        details_type = details.get("type")
        savings_ms = details.get("overallSavingsMs")
        has_savings = isinstance(savings_ms, (int, float)) and savings_ms > 0
        metric_savings = audit.get("metricSavings") or {}
        has_savings = has_savings or any(isinstance(v, (int, float)) and v > 0 for v in metric_savings.values())
        is_failing = isinstance(score, (int, float)) and score < 1.0
        has_error = bool(audit.get("errorMessage"))
        if not (is_failing or has_savings or has_error):
            continue
        problems.append(
            {
                "id": audit_id,
                "title": audit.get("title"),
                "score": score,
                "displayValue": audit.get("displayValue"),
                "explanation": audit.get("explanation"),
                "detailsType": details_type,
                "savingsMs": savings_ms if has_savings else None,
                "metricSavings": metric_savings,
                "errorMessage": audit.get("errorMessage"),
            }
        )

    def _sort_key(item: Dict[str, Any]) -> tuple:
        score = item.get("score")
        score_missing = 1 if not isinstance(score, (int, float)) else 0
        score_value = float(score) if isinstance(score, (int, float)) else 1.0
        savings = item.get("savingsMs")
        savings_value = float(savings) if isinstance(savings, (int, float)) else 0.0
        return (score_missing, score_value, -savings_value)

    problems.sort(key=_sort_key)
    return problems[:12]


def extract_issues_by_category(result: Dict[str, Any], threshold: float = 1.0) -> Dict[str, Any]:
    """Pinpoint failing audits grouped by Lighthouse category.

    Only includes audits referenced by each category's auditRefs.
    """
    lighthouse = result.get("lighthouseResult", {})
    categories = lighthouse.get("categories", {})
    audits = lighthouse.get("audits", {})

    grouped: Dict[str, Any] = {}
    for cid, cat in categories.items():
        audit_refs = cat.get("auditRefs") or []
        issues: List[Dict[str, Any]] = []

        for ref in audit_refs:
            audit_id = ref.get("id")
            if not audit_id:
                continue
            audit = audits.get(audit_id) or {}
            if not audit:
                continue

            mode = audit.get("scoreDisplayMode")
            if mode in {"not_applicable", "notApplicable", "manual", "informative"}:
                continue

            details = audit.get("details") if isinstance(audit.get("details"), dict) else {}
            details_type = details.get("type")
            savings_ms = details.get("overallSavingsMs")
            score = audit.get("score")
            is_failing = isinstance(score, (int, float)) and score < threshold
            is_opportunity = details_type == "opportunity" and isinstance(savings_ms, (int, float)) and savings_ms > 0
            metric_savings = audit.get("metricSavings") or {}
            is_opportunity = is_opportunity or any(isinstance(v, (int, float)) and v > 0 for v in metric_savings.values())
            has_error = bool(audit.get("errorMessage"))

            if not (is_failing or is_opportunity or has_error):
                continue

            issues.append(
                {
                    "id": audit_id,
                    "title": audit.get("title"),
                    "score": score,
                    "weight": ref.get("weight"),
                    "group": ref.get("group"),
                    "displayValue": audit.get("displayValue"),
                    "detailsType": details_type,
                    "overallSavingsMs": savings_ms,
                    "metricSavings": metric_savings,
                    "explanation": audit.get("explanation"),
                    "errorMessage": audit.get("errorMessage"),
                }
            )

        def _sort_key(x: Dict[str, Any]) -> tuple:
            score = x.get("score")
            score_missing = 1 if score is None else 0
            score_value = score if isinstance(score, (int, float)) else 1.0
            return (score_missing, score_value, -(x.get("weight") or 0), -(x.get("overallSavingsMs") or 0))

        issues.sort(key=_sort_key)
        grouped[cid] = {
            "title": cat.get("title", cid),
            "score": cat.get("score"),
            "issues": issues,
        }

    return grouped


def build_summary_payload(raw: Dict[str, Any], strategy: str) -> Dict[str, Any]:
    lighthouse = raw.get("lighthouseResult", {})
    return {
        "strategy": strategy,
        "requestedUrl": lighthouse.get("requestedUrl"),
        "finalUrl": lighthouse.get("finalUrl"),
        "fetchTime": lighthouse.get("fetchTime"),
        "lighthouseVersion": lighthouse.get("lighthouseVersion"),
        "configSettings": lighthouse.get("configSettings"),
        "runWarnings": lighthouse.get("runWarnings") or [],
        "fieldData": {
            "url": raw.get("loadingExperience") or None,
            "origin": raw.get("originLoadingExperience") or None,
        },
        "runtimeError": lighthouse.get("runtimeError"),
        "unscoredCategories": [k for k, v in lighthouse.get("categories", {}).items() if v.get("score") is None],
        "categoryScores": extract_category_scores(raw),
        "keyMetrics": extract_key_metrics(raw),
    }


def build_analysis_payload(raw: Dict[str, Any], strategy: str) -> Dict[str, Any]:
    summary = build_summary_payload(raw, strategy)
    problems = extract_problematic_audits(raw)
    summary["problems"] = problems
    summary["weakCategories"] = [
        c for c in summary["categoryScores"] if c["score"] < CATEGORY_THRESHOLDS.get(c["id"], 0.9)
    ]
    summary["issuesByCategory"] = extract_issues_by_category(raw)
    summary["pinpoint"] = extract_pinpoint_evidence(raw, limit=10)
    return summary


def print_human_summary(payloads: List[Dict[str, Any]]) -> None:
    for payload in payloads:
        print(f"\n=== {payload['strategy'].upper()} SUMMARY ===")
        print(f"URL: {payload.get('finalUrl') or payload.get('requestedUrl')}")
        print(f"Fetched: {payload.get('fetchTime')}")
        if payload.get("runtimeError"):
            print(f"Runtime error: {payload['runtimeError']}")
        for warning in payload.get("runWarnings", []):
            print(f"Warning: {warning}")
        field = payload.get("fieldData", {})
        print("Field data (separate from lab):")
        for scope in ("url", "origin"):
            data = field.get(scope)
            print(f"  {scope}: " + (json.dumps(data, ensure_ascii=False) if data else "unavailable"))
        print(f"Status: {payload.get('status')} | unscored: {payload.get('unscoredCategories', [])} | missing requested: {payload.get('missingRequestedCategories', [])}")
        print("Category scores (0-1):")
        for cat in payload.get("categoryScores", []):
            print(f"  - {cat['title']}: {cat['score']:.2f} ({cat['rating']})")
        print("Key metrics:")
        for name, metric in payload.get("keyMetrics", {}).items():
            display = metric.get("displayValue") or metric.get("numericValue")
            score = metric.get("score")
            score_txt = f" | score {score:.2f}" if isinstance(score, (int, float)) else ""
            print(f"  - {name}: {display}{score_txt}")


def print_human_analysis(payloads: List[Dict[str, Any]]) -> None:
    for payload in payloads:
        print(f"\n=== {payload['strategy'].upper()} PERFORMANCE ANALYSIS ===")
        runtime_error = payload.get("runtimeError")
        if runtime_error:
            code = runtime_error.get("code")
            msg = runtime_error.get("message")
            print(f"Runtime error: {code} - {msg}")

        print("Weak categories:")
        weak = payload.get("weakCategories") or []
        if not weak:
            print("  No weak scores among returned categories; missing results are not passes.")
        else:
            for cat in weak:
                print(f"  - {cat['title']}: {cat['score']:.2f} ({cat['rating']})")

        issues_by_cat = payload.get("issuesByCategory") or {}
        if issues_by_cat:
            print("\nIssues by category (referenced failing audits):")
            for cid, info in issues_by_cat.items():
                issues = info.get("issues") or []
                if not issues:
                    continue
                title = info.get("title") or cid
                cat_score = info.get("score")
                cat_score_txt = f" score={cat_score:.2f}" if isinstance(cat_score, (int, float)) else ""
                print(f"  [{title}]{cat_score_txt}")
                for issue in issues[:10]:
                    name = issue.get("title") or issue.get("id")
                    score = issue.get("score")
                    score_txt = f" score={score:.2f}" if isinstance(score, (int, float)) else " score=n/a"
                    dv = issue.get("displayValue")
                    dt = issue.get("detailsType")
                    savings = issue.get("overallSavingsMs")
                    savings_txt = f" approxSavingsMs~{savings:.0f}ms" if isinstance(savings, (int, float)) and savings > 0 else ""
                    meta = " | ".join([x for x in [dt, savings_txt] if x])
                    meta_txt = f" | {meta}" if meta else ""
                    print(f"    - {name}{score_txt}{meta_txt}")
                    if dv:
                        print(f"        detail: {dv}")
                    if issue.get("errorMessage"):
                        print(f"        error: {issue['errorMessage']}")
                    if issue.get("explanation"):
                        print(f"        why: {issue['explanation']}")

        pinpoint = payload.get("pinpoint") or {}
        if pinpoint:
            print("\nPinpoint evidence (URLs/timing/bytes):")
            if pinpoint.get("slowestRequests"):
                print("  Slowest requests:")
                for r in pinpoint["slowestRequests"]:
                    print(
                        f"    - {r.get('url')} | {r.get('resourceType')} | timeMs={r.get('networkDurationMs')} | transferBytes={r.get('transferSizeBytes')}"
                    )
            if pinpoint.get("largestTransfers"):
                print("  Largest transfers:")
                for r in pinpoint["largestTransfers"]:
                    print(
                        f"    - {r.get('url')} | {r.get('resourceType')} | transferBytes={r.get('transferSizeBytes')} | timeMs={r.get('networkDurationMs')}"
                    )
            if pinpoint.get("renderBlocking"):
                print("  Render blocking (audit table):")
                for r in pinpoint["renderBlocking"]:
                    print(
                        f"    - {r.get('url')} | durationMs={r.get('durationMs')} | totalBytes={r.get('totalBytes')} | timeMs={r.get('networkDurationMs')}"
                    )
            if pinpoint.get("unusedJavaScript"):
                print("  Unused JavaScript (audit table):")
                for r in pinpoint["unusedJavaScript"]:
                    print(
                        f"    - {r.get('url')} | wastedBytes={r.get('wastedBytes')} | totalBytes={r.get('totalBytes')} | timeMs={r.get('networkDurationMs')}"
                    )
            if pinpoint.get("imageDelivery"):
                print("  Image delivery (audit table + DOM node):")
                for r in pinpoint["imageDelivery"]:
                    label = r.get("nodeLabel") or ""
                    print(
                        f"    - {r.get('url')} | wastedBytes={r.get('wastedBytes')} | sizeBytes={r.get('resourceSizeBytes')} | timeMs={r.get('networkDurationMs')} {label}"
                    )
                    if r.get("selector"):
                        print(f"        selector: {r.get('selector')}")
                    if r.get("reasons"):
                        for reason in r.get("reasons"):
                            print(f"        reason: {reason}")
            if pinpoint.get("hugePayloads"):
                print("  Huge payloads (audit list):")
                for r in pinpoint["hugePayloads"]:
                    print(f"    - {r.get('url')} | totalBytes={r.get('totalBytes')} | timeMs={r.get('networkDurationMs')}")

            if pinpoint.get("mainThreadWork") and (pinpoint["mainThreadWork"].get("items") or pinpoint["mainThreadWork"].get("totalMs")):
                mt = pinpoint["mainThreadWork"]
                total_ms = mt.get("totalMs")
                total_txt = f" totalMs={total_ms:.0f}" if isinstance(total_ms, (int, float)) else ""
                print(f"  Main-thread work breakdown (audit table):{total_txt}")
                for r in mt.get("items") or []:
                    print(f"    - {r.get('category')} | durationMs={r.get('durationMs')}")

            if pinpoint.get("jsBootupTime"):
                print("  JS execution time by URL (bootup-time audit):")
                for r in pinpoint["jsBootupTime"]:
                    print(
                        f"    - {r.get('url')} | totalCpuMs={r.get('totalCpuMs')} | scriptingMs={r.get('scriptingMs')} | parseCompileMs={r.get('scriptParseCompileMs')}"
                    )

            if pinpoint.get("longTasks") and (pinpoint["longTasks"].get("topUrls") or pinpoint["longTasks"].get("longestTasks")):
                lt = pinpoint["longTasks"]
                if lt.get("topUrls"):
                    print("  Long tasks (grouped by URL):")
                    for r in lt.get("topUrls"):
                        print(
                            f"    - {r.get('url')} | count={r.get('count')} | totalDurationMs={r.get('totalDurationMs'):.0f} | maxDurationMs={r.get('maxDurationMs'):.0f}"
                        )
                if lt.get("longestTasks"):
                    print("  Longest individual tasks:")
                    for r in lt.get("longestTasks"):
                        print(
                            f"    - {r.get('url')} | durationMs={r.get('durationMs')} | startTimeMs={r.get('startTimeMs')}"
                        )

            if pinpoint.get("scriptTreemap") and (pinpoint["scriptTreemap"].get("topUnusedBytes") or pinpoint["scriptTreemap"].get("topResourceBytes")):
                st = pinpoint["scriptTreemap"]
                if st.get("topUnusedBytes"):
                    print("  Script treemap (highest unused bytes):")
                    for r in st.get("topUnusedBytes"):
                        pct = r.get("unusedPercent")
                        pct_txt = f" unusedPct={pct:.1f}%" if isinstance(pct, (int, float)) else ""
                        print(
                            f"    - {r.get('name')} | unusedBytes={r.get('unusedBytes')} | resourceBytes={r.get('resourceBytes')} | encodedBytes={r.get('encodedBytes')}{pct_txt}"
                        )

        problems = payload.get("problems") or []
        if not problems:
            print("No problematic audits detected.")
            continue

        print("Top issues:")
        for issue in problems:
            title = issue.get("title") or issue.get("id")
            score = issue.get("score")
            score_txt = f" score={score:.2f}" if isinstance(score, (int, float)) else ""
            display = issue.get("displayValue")
            savings = issue.get("savingsMs")
            savings_txt = f" | approxSavingsMs~{savings:.0f}ms" if isinstance(savings, (int, float)) and savings > 0 else ""
            explanation = issue.get("explanation")
            details_type = issue.get("detailsType")
            print(f"  - {title}{score_txt}{savings_txt}")
            if display:
                print(f"      detail: {display}")
            if explanation:
                print(f"      why: {explanation}")
            if details_type:
                print(f"      details-type: {details_type}")


def derive_output_paths(url: str, strategy: str, output_dir: Path) -> Path:
    timestamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    # Never include path/query credentials in filenames; exclusive creation prevents overwrites.
    slug = slugify(urlsplit(url).hostname or "offline")[:60]
    return output_dir / f"pagespeed_{slug}_{strategy}_{timestamp}_{uuid.uuid4().hex[:8]}.json"


def validate_url(value):
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        port = parsed.port
        if parsed.scheme not in {"http", "https"} or not host or parsed.username or parsed.password:
            raise ValueError
        if any(c.isspace() or ord(c) < 32 for c in value):
            raise ValueError
        if host.lower().rstrip('.') == 'localhost' or host.lower().endswith(('.localhost', '.local')):
            raise ValueError
        try:
            addr = ipaddress.ip_address(host)
        except ValueError:
            addr = None
        if addr is not None and not addr.is_global:
            raise ValueError
        return value
    except ValueError:
        raise argparse.ArgumentTypeError("Use a public HTTP(S) URL without embedded credentials.") from None


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse can echo arbitrary unknown arguments or secret-bearing URLs.
        self.print_usage(sys.stderr)
        self.exit(2, "Invalid arguments; use --help for accepted flags and values.\n")


def parse_args():
    parser = SafeParser(description="Run Google PSI or analyze a saved PSI response without network access.")
    parser.add_argument("url", nargs="?", type=validate_url)
    parser.add_argument("--input-file", type=Path, help="Saved PSI JSON; requires one explicit strategy, no URL")
    parser.add_argument("--strategy", choices=["mobile", "desktop", "both"], default="both")
    parser.add_argument("--mode", choices=["summary", "analysis", "full"], default="analysis")
    parser.add_argument("--output-format", choices=["human", "json"], default="human")
    parser.add_argument("--save-raw", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=Path.cwd() / "pagespeed_reports", help="Raw files directory (default: current directory/pagespeed_reports)")
    parser.add_argument("--api-key-env", default="PAGE_SPEED_INSIGHTS_API_KEY,PAGESPEED_API_KEY", help="Comma-separated environment variable names, first nonempty wins")
    parser.add_argument("--allow-keyless", action="store_true", help="Explicitly try the API without a configured key")
    parser.add_argument("--categories", nargs="+", choices=DEFAULT_CATEGORIES, default=DEFAULT_CATEGORIES)
    parser.add_argument("--locale")
    parser.add_argument("--utm-source")
    parser.add_argument("--utm-campaign")
    parser.add_argument("--max-retries", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=120, help="Per-request connect/read timeout in seconds")
    parser.add_argument("--retry-backoff-base-seconds", type=float, default=1)
    parser.add_argument("--retry-backoff-max-seconds", type=float, default=8)
    args = parser.parse_args()
    if bool(args.url) == bool(args.input_file) or (args.input_file and args.strategy == "both"):
        parser.error("Specify either URL or input file with one strategy")
    if not 0 <= args.max_retries <= 10:
        parser.error("Retry count must be 0-10")
    for value in (args.timeout, args.retry_backoff_base_seconds, args.retry_backoff_max_seconds):
        if not math.isfinite(value) or not 0 <= value <= 600:
            parser.error("Time values must be finite, nonnegative and <=600")
    if args.timeout == 0 or args.retry_backoff_base_seconds > args.retry_backoff_max_seconds:
        parser.error("Invalid timeout/backoff")
    if not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n.strip()) for n in args.api_key_env.split(',')):
        parser.error("Invalid environment variable names")
    return args


def validate_payload(raw):
    if not isinstance(raw, dict) or raw.get("error"):
        raise AnalyzerError("Expected a PSI JSON response, not an API error or JSON array.")
    lh = raw.get("lighthouseResult")
    if not isinstance(lh, dict):
        raise AnalyzerError("Response has no Lighthouse result.")
    for name in ("audits", "categories"):
        if lh.get(name) is None:
            lh[name] = {}
        if not isinstance(lh[name], dict):
            raise AnalyzerError("Unexpected Lighthouse audit/category structure.")
    return raw


def main():
    args = parse_args()
    secrets = tuple(os.getenv(n.strip(), '') for n in args.api_key_env.split(','))
    api_key = get_api_key(args.api_key_env)
    if not args.input_file and not api_key and not args.allow_keyless:
        print("Missing API key: set PAGE_SPEED_INSIGHTS_API_KEY or PAGESPEED_API_KEY (or your --api-key-env). Use --allow-keyless to try without one.", file=sys.stderr)
        return 2
    strategies = [args.strategy] if args.strategy != "both" else ["mobile", "desktop"]
    payloads = []
    failed = False
    for strategy in strategies:
        try:
            if args.input_file:
                raw = json.loads(args.input_file.read_text(encoding="utf-8-sig"))
            else:
                raw = run_pagespeed(args.url, strategy, api_key, args.categories,
                    locale=args.locale, utm_source=args.utm_source, utm_campaign=args.utm_campaign,
                    max_retries=args.max_retries, timeout=args.timeout,
                    retry_backoff_base_seconds=args.retry_backoff_base_seconds,
                    retry_backoff_max_seconds=args.retry_backoff_max_seconds)
            raw = validate_payload(redact(raw, secrets))
            lh = raw['lighthouseResult']
            missing_categories = [c for c in args.categories if c not in lh['categories']] if not args.input_file else []
            run_failed = bool(lh.get('runtimeError')) or not lh['categories'] or bool(missing_categories) or any(c.get('score') is None for c in lh['categories'].values())
            failed = failed or run_failed
            saved = None
            if args.mode == "full" or args.save_raw:
                dest = derive_output_paths(args.url or 'https://offline.invalid', strategy, args.output_dir)
                save_json(raw, dest)
                saved = redact(str(dest.resolve()), secrets)
                print(f"Saved redacted raw response to {saved}", file=sys.stderr)
            builder = build_analysis_payload if args.mode == "analysis" else build_summary_payload
            payload = builder(raw, strategy) if args.mode != "full" else {
                "strategy": strategy, "rawFile": saved, "runtimeError": lh.get('runtimeError')}
            payload['missingRequestedCategories'] = missing_categories
            payload['status'] = 'incomplete' if run_failed else 'ok'
            payloads.append(payload)
        except (AnalyzerError, OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
            failed = True
            message = str(exc) if isinstance(exc, AnalyzerError) else "Could not read, process or write report; check JSON structure and file permissions."
            payloads.append({"strategy": strategy, "status": "error", "error": redact(message, secrets)})
    payloads = redact(payloads, secrets)
    if args.output_format == "json":
        print(json.dumps(payloads, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        for payload in payloads:
            if payload.get('error'):
                print(f"{payload['strategy']}: {payload['error']}", file=sys.stderr)
            elif args.mode == 'full':
                print(json.dumps(payload, ensure_ascii=False))
            else:
                print_human_summary([payload])
                if args.mode == 'analysis':
                    print_human_analysis([payload])
    return 1 if failed else 0


def entrypoint():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        return main()
    except KeyboardInterrupt:
        print("Interrupted by user.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(entrypoint())
