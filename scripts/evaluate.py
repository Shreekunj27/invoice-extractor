import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

# Ensure project root is on sys.path when running `python scripts/evaluate.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.extractor import extract_invoice
from src.parser import parse_uploaded_file
from src.validator import validate_invoice

SAMPLES_DIR = ROOT_DIR / "data" / "samples"
GROUND_TRUTH_PATH = ROOT_DIR / "data" / "ground_truth.json"
REPORT_PATH = ROOT_DIR / "data" / "evaluation_report.json"

FIELDS = ["vendor", "invoice_number", "date", "line_items", "tax", "total"]


def norm_str(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    cleaned = " ".join(str(val).strip().lower().split())
    return cleaned or None


def float_match(a: Optional[float], b: Optional[float], tol: float = 0.01) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def line_items_match(extracted_items: list, gt_items: list) -> bool:
    if len(extracted_items) != len(gt_items):
        return False
    ext_sum = round(sum(item.amount for item in extracted_items), 2)
    gt_sum = round(sum(item["amount"] for item in gt_items), 2)
    return float_match(ext_sum, gt_sum)


def extract_with_retry(parsed, max_retries: int = 3):
    """Retry politely if the free-tier API hits a brief rate limit (429)."""
    for attempt in range(1, max_retries + 1):
        try:
            return extract_invoice(parsed)
        except Exception as exc:
            if attempt == max_retries:
                raise
            wait_sec = 4 * attempt
            print(f"  [retry {attempt}/{max_retries}] {exc} — waiting {wait_sec}s...")
            time.sleep(wait_sec)


def main():
    records = json.loads(GROUND_TRUTH_PATH.read_text(encoding="utf-8"))

    field_hits = defaultdict(int)
    field_total = defaultdict(int)
    layout_hits = defaultdict(int)
    layout_total = defaultdict(int)

    expected_error_cases = 0
    caught_error_cases = 0
    clean_cases = 0
    clean_passed = 0

    detailed_results: list[dict[str, Any]] = []

    print(f"Running evaluation on {len(records)} invoices...\n")

    for idx, rec in enumerate(records, start=1):
        filename = rec["filename"]
        layout = rec["layout"]
        gt = rec["ground_truth"]
        expected_issues = set(rec["expected_issues"])

        file_bytes = (SAMPLES_DIR / filename).read_bytes()
        parsed = parse_uploaded_file(filename, file_bytes)
        extracted = extract_with_retry(parsed)
        validation = validate_invoice(extracted)

        checks = {
            "vendor": norm_str(extracted.vendor) == norm_str(gt["vendor"]),
            "invoice_number": norm_str(extracted.invoice_number) == norm_str(gt["invoice_number"]),
            "date": norm_str(extracted.date) == norm_str(gt["date"]),
            "line_items": line_items_match(extracted.line_items, gt["line_items"]),
            "tax": float_match(extracted.tax, gt["tax"]),
            "total": float_match(extracted.total, gt["total"]),
        }

        for f_name, passed in checks.items():
            field_total[f_name] += 1
            layout_total[layout] += 1
            if passed:
                field_hits[f_name] += 1
                layout_hits[layout] += 1

        detected_codes = {issue.code for issue in validation.issues}
        if expected_issues:
            expected_error_cases += 1
            val_ok = expected_issues.issubset(detected_codes)
            if val_ok:
                caught_error_cases += 1
        else:
            clean_cases += 1
            val_ok = validation.is_valid
            if val_ok:
                clean_passed += 1

        score_str = f"{sum(checks.values())}/{len(FIELDS)}"
        status_icon = "PASS" if all(checks.values()) and val_ok else "CHECK"
        print(f"[{idx:02d}/{len(records)}] {filename:<34} Fields: {score_str} | Validator: {'OK' if val_ok else 'MISS'} ({status_icon})")

        detailed_results.append(
            {
                "filename": filename,
                "layout": layout,
                "field_checks": checks,
                "expected_issues": sorted(expected_issues),
                "detected_issues": sorted(detected_codes),
                "validator_ok": val_ok,
                "confidence": validation.confidence,
            }
        )

        # Gentle pause to stay comfortably within free-tier RPM limits
        time.sleep(1.0)

    total_hits = sum(field_hits.values())
    total_fields = sum(field_total.values())
    overall_acc = (total_hits / total_fields * 100.0) if total_fields else 0.0

    print("\n" + "=" * 60)
    print(f"OVERALL FIELD-LEVEL ACCURACY: {overall_acc:.1f}% ({total_hits}/{total_fields} fields across {len(layout_total)} layouts)")
    print("=" * 60)

    print("\nPer-Field Accuracy:")
    for f_name in FIELDS:
        acc = field_hits[f_name] / field_total[f_name] * 100.0
        print(f"  - {f_name:<16}: {acc:5.1f}% ({field_hits[f_name]}/{field_total[f_name]})")

    print("\nPer-Layout Accuracy:")
    for layout in sorted(layout_total.keys()):
        acc = layout_hits[layout] / layout_total[layout] * 100.0
        print(f"  - {layout:<22}: {acc:5.1f}% ({layout_hits[layout]}/{layout_total[layout]})")

    print("\nRule-Based Validator Performance:")
    print(f"  - Rigged errors caught : {caught_error_cases}/{expected_error_cases} ({caught_error_cases / expected_error_cases * 100.0:.1f}%)")
    print(f"  - Clean invoices valid : {clean_passed}/{clean_cases} ({clean_passed / clean_cases * 100.0:.1f}%)")

    report = {
        "overall_accuracy_pct": round(overall_acc, 2),
        "total_fields_correct": total_hits,
        "total_fields_evaluated": total_fields,
        "layouts_count": len(layout_total),
        "per_field_accuracy_pct": {
            f: round(field_hits[f] / field_total[f] * 100.0, 2) for f in FIELDS
        },
        "per_layout_accuracy_pct": {
            l: round(layout_hits[l] / layout_total[l] * 100.0, 2) for l in sorted(layout_total.keys())
        },
        "validator_rigged_errors_caught": f"{caught_error_cases}/{expected_error_cases}",
        "validator_clean_passed": f"{clean_passed}/{clean_cases}",
        "details": detailed_results,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved detailed report to {REPORT_PATH}")


if __name__ == "__main__":
    main()