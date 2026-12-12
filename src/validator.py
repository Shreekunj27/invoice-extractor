from datetime import datetime
import re
from typing import List

from src.schemas import InvoiceData, ValidationIssue, ValidationResult

ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TOLERANCE = 0.01  # Allows 1-cent floating-point tolerance


def validate_invoice(invoice: InvoiceData) -> ValidationResult:
    """Run deterministic rule-based checks on an extracted invoice."""
    issues: List[ValidationIssue] = []

    # 1. Missing required fields check
    if not invoice.vendor or not invoice.vendor.strip():
        issues.append(
            ValidationIssue(
                code="missing_field",
                severity="error",
                message="Missing vendor name.",
            )
        )

    if not invoice.invoice_number or not invoice.invoice_number.strip():
        issues.append(
            ValidationIssue(
                code="missing_field",
                severity="error",
                message="Missing invoice number.",
            )
        )

    if not invoice.date or not invoice.date.strip():
        issues.append(
            ValidationIssue(
                code="missing_field",
                severity="error",
                message="Missing invoice date.",
            )
        )

    if not invoice.line_items:
        issues.append(
            ValidationIssue(
                code="missing_field",
                severity="error",
                message="No line items were extracted.",
            )
        )

    if invoice.total is None:
        issues.append(
            ValidationIssue(
                code="missing_field",
                severity="error",
                message="Missing invoice total.",
            )
        )

    if invoice.tax is None:
        issues.append(
            ValidationIssue(
                code="missing_tax",
                severity="warning",
                message="Tax field is absent; treated as 0.00 for total calculation.",
            )
        )

    # 2. Date format & calendar validity check (YYYY-MM-DD)
    if invoice.date and invoice.date.strip():
        date_str = invoice.date.strip()
        if not ISO_DATE_PATTERN.match(date_str):
            issues.append(
                ValidationIssue(
                    code="invalid_date",
                    severity="error",
                    message=f"Date '{date_str}' is not in YYYY-MM-DD format.",
                )
            )
        else:
            try:
                parsed_date = datetime.strptime(date_str, "%Y-%m-%d")
                if not (2000 <= parsed_date.year <= 2035):
                    issues.append(
                        ValidationIssue(
                            code="date_out_of_range",
                            severity="warning",
                            message=f"Invoice year {parsed_date.year} looks unusual.",
                        )
                    )
            except ValueError:
                issues.append(
                    ValidationIssue(
                        code="invalid_date",
                        severity="error",
                        message=f"Date '{date_str}' is not a valid calendar date.",
                    )
                )

    # 3. Line-item math & negative value checks
    for idx, item in enumerate(invoice.line_items, start=1):
        if item.amount < 0:
            issues.append(
                ValidationIssue(
                    code="negative_value",
                    severity="warning",
                    message=f"Line item {idx} ('{item.description}') has a negative amount ({item.amount:.2f}).",
                )
            )
        if item.quantity is not None and item.unit_price is not None:
            expected_line = round(item.quantity * item.unit_price, 2)
            if abs(expected_line - item.amount) > TOLERANCE:
                issues.append(
                    ValidationIssue(
                        code="line_item_mismatch",
                        severity="warning",
                        message=(
                            f"Line item {idx} ('{item.description}'): "
                            f"{item.quantity} x {item.unit_price:.2f} = {expected_line:.2f}, "
                            f"but printed amount is {item.amount:.2f}."
                        ),
                    )
                )

    # 4. Grand total sum check: sum(line_items) + tax == total
    computed_subtotal = round(sum(item.amount for item in invoice.line_items), 2)
    tax_amount = invoice.tax if invoice.tax is not None else 0.0
    computed_total = round(computed_subtotal + tax_amount, 2)

    has_sum_mismatch = False
    if invoice.total is not None and abs(computed_total - invoice.total) > TOLERANCE:
        has_sum_mismatch = True
        issues.append(
            ValidationIssue(
                code="sum_mismatch",
                severity="error",
                message=(
                    f"Mismatch: items plus tax = {computed_total:.2f}, "
                    f"total reads {invoice.total:.2f}"
                ),
            )
        )

    # 5. Confidence flag calculation
    error_count = sum(1 for issue in issues if issue.severity == "error")
    warning_count = sum(1 for issue in issues if issue.severity == "warning")

    if error_count == 0 and warning_count == 0:
        confidence = "High"
    elif has_sum_mismatch or error_count >= 2:
        confidence = "Low"
    else:
        confidence = "Medium"

    return ValidationResult(
        is_valid=(error_count == 0),
        confidence=confidence,
        computed_subtotal=computed_subtotal,
        computed_total=computed_total,
        extracted_total=invoice.total,
        issues=issues,
    )