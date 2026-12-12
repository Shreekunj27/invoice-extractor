import os
from typing import Optional

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.extractor import extract_invoice
from src.parser import ParsedInput, parse_pasted_text, parse_uploaded_file
from src.schemas import InvoiceData, LineItem
from src.validator import validate_invoice

load_dotenv()

st.set_page_config(
    page_title="Invoice Data Extractor",
    page_icon="🧾",
    layout="wide",
)


def get_api_key() -> Optional[str]:
    """Load API key from Streamlit Secrets (cloud) or .env (local)."""
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY")


def get_model_name() -> str:
    try:
        if "GEMINI_MODEL" in st.secrets:
            return st.secrets["GEMINI_MODEL"]
    except Exception:
        pass
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def invoice_to_csv_bytes(invoice: InvoiceData, validation) -> bytes:
    """Flatten invoice header + line items into a clean CSV for export."""
    rows = []
    status = "VALID" if validation.is_valid else "FLAGGED_FOR_REVIEW"
    if invoice.line_items:
        for item in invoice.line_items:
            rows.append(
                {
                    "vendor": invoice.vendor or "",
                    "invoice_number": invoice.invoice_number or "",
                    "date": invoice.date or "",
                    "item_description": item.description,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "item_amount": item.amount,
                    "tax": invoice.tax,
                    "extracted_total": invoice.total,
                    "computed_total": validation.computed_total,
                    "confidence": validation.confidence,
                    "validation_status": status,
                }
            )
    else:
        rows.append(
            {
                "vendor": invoice.vendor or "",
                "invoice_number": invoice.invoice_number or "",
                "date": invoice.date or "",
                "item_description": "",
                "quantity": None,
                "unit_price": None,
                "item_amount": None,
                "tax": invoice.tax,
                "extracted_total": invoice.total,
                "computed_total": validation.computed_total,
                "confidence": validation.confidence,
                "validation_status": status,
            }
        )
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8")


def _clean_optional_float(val) -> Optional[float]:
    if val is None or pd.isna(val) or str(val).strip() == "":
        return None
    return float(val)


# --- Header ---
st.title("🧾 Invoice Data Extractor")
st.caption("Upload an invoice (PDF, PNG, JPG, TXT) or paste its text. Parsed locally first, then extracted into validated JSON.")

# --- Input Section ---
col_upload, col_paste = st.columns(2, gap="large")

with col_upload:
    st.subheader("Upload a file")
    uploaded_file = st.file_uploader(
        "Drop an invoice here (PDF, PNG, JPG, TXT)",
        type=["pdf", "png", "jpg", "jpeg", "txt"],
    )

with col_paste:
    st.subheader("Or paste invoice text")
    pasted_text = st.text_area(
        "Paste raw invoice text",
        height=155,
        placeholder=(
            "ACME Supplies\n"
            "Invoice INV-2041\n"
            "Date 2026-11-18\n"
            "Widgets x 4  40.00\n"
            "Cables x 2   15.00\n"
            "Tax           5.50\n"
            "Total        62.00"
        ),
        label_visibility="collapsed",
    )

btn_col, note_col = st.columns([1, 3])
with btn_col:
    extract_clicked = st.button("Extract data", type="primary", use_container_width=True)
with note_col:
    st.caption("The file is parsed locally first, then sent to the LLM. Math & date checks run deterministically in Python.")

if extract_clicked:
    try:
        if uploaded_file is not None:
            parsed: ParsedInput = parse_uploaded_file(uploaded_file.name, uploaded_file.getvalue())
        elif pasted_text.strip():
            parsed = parse_pasted_text(pasted_text)
        else:
            st.warning("Please upload an invoice file or paste invoice text first.")
            st.stop()

        with st.spinner("Parsing locally & extracting structured fields..."):
            extracted = extract_invoice(
                parsed,
                api_key=get_api_key(),
                model=get_model_name(),
            )
            validation = validate_invoice(extracted)

        st.session_state["parsed_input"] = parsed
        st.session_state["invoice_data"] = extracted
        st.session_state["validation_result"] = validation
        st.session_state["edit_mode"] = False
    except Exception as exc:
        st.error(f"Extraction failed: {exc}")

# --- Review Section (Side-by-Side) ---
if "invoice_data" in st.session_state:
    st.divider()
    st.subheader("Invoice Data Extractor - Review")

    parsed: ParsedInput = st.session_state["parsed_input"]
    invoice: InvoiceData = st.session_state["invoice_data"]
    validation = st.session_state["validation_result"]

    left_col, right_col = st.columns(2, gap="large")

    # Left: Original Invoice
    with left_col:
        st.markdown(f"**Original Invoice** (`{parsed.filename}`)")
        if parsed.input_type == "image" and parsed.image_bytes:
            st.image(parsed.image_bytes, use_container_width=True)
        else:
            st.code(parsed.text or "", language=None)

    # Right: Extracted Fields + Validation + Edit/Export
    with right_col:
        header_c1, header_c2 = st.columns([2, 1])
        with header_c1:
            st.markdown("**Extracted Fields**")
        with header_c2:
            conf_colors = {"High": "🟢", "Medium": "🟠", "Low": "🔴"}
            st.markdown(f"**Confidence:** {conf_colors.get(validation.confidence, '⚪')} `{validation.confidence}`")

        # Validation Alert Banner
        if not validation.is_valid:
            error_lines = "\n".join(f"- {issue.message}" for issue in validation.issues)
            st.error(
                f"**Flagged for human review before export**\n\n{error_lines}"
            )
        elif validation.issues:
            warn_lines = "\n".join(f"- {issue.message}" for issue in validation.issues)
            st.warning(f"**Passed with warnings:**\n\n{warn_lines}")
        else:
            st.success(
                f"All checks passed — Items ({validation.computed_subtotal:.2f}) + "
                f"Tax ({(invoice.tax or 0.0):.2f}) = Total ({validation.computed_total:.2f})."
            )

        # Toggle between Read-Only Review and Edit Mode
        if not st.session_state.get("edit_mode", False):
            summary_df = pd.DataFrame(
                [
                    {"Field": "Vendor", "Value": invoice.vendor or "— (Missing)"},
                    {"Field": "Invoice No.", "Value": invoice.invoice_number or "— (Missing)"},
                    {"Field": "Date", "Value": invoice.date or "— (Missing)"},
                    {"Field": "Line Items", "Value": f"{len(invoice.line_items)} items (Subtotal: {validation.computed_subtotal:.2f})"},
                    {"Field": "Tax", "Value": f"{invoice.tax:.2f}" if invoice.tax is not None else "— (Missing)"},
                    {"Field": "Total", "Value": f"{invoice.total:.2f}" if invoice.total is not None else "— (Missing)"},
                ]
            )
            st.dataframe(summary_df, use_container_width=True, hide_index=True)

            if invoice.line_items:
                st.markdown("**Line Items**")
                items_df = pd.DataFrame([item.model_dump() for item in invoice.line_items])
                st.dataframe(items_df, use_container_width=True, hide_index=True)

            act1, act2 = st.columns(2)
            with act1:
                if st.button("✏️ Edit fields", use_container_width=True):
                    st.session_state["edit_mode"] = True
                    st.rerun()
            with act2:
                csv_bytes = invoice_to_csv_bytes(invoice, validation)
                export_name = f"{(invoice.invoice_number or 'invoice').replace(' ', '_')}_extracted.csv"
                st.download_button(
                    label="⬇️ Export CSV",
                    data=csv_bytes,
                    file_name=export_name,
                    mime="text/csv",
                    use_container_width=True,
                )
        else:
            st.info("Edit any field below and click **Save & Re-validate** to re-run rule checks.")
            with st.form("edit_invoice_form"):
                e_vendor = st.text_input("Vendor", value=invoice.vendor or "")
                e_inv_no = st.text_input("Invoice No.", value=invoice.invoice_number or "")
                e_date = st.text_input("Date (YYYY-MM-DD)", value=invoice.date or "")

                t_col1, t_col2 = st.columns(2)
                with t_col1:
                    e_tax = st.number_input("Tax", value=float(invoice.tax or 0.0), step=0.50, format="%.2f")
                with t_col2:
                    e_total = st.number_input("Total", value=float(invoice.total or 0.0), step=0.50, format="%.2f")

                st.markdown("**Edit Line Items**")
                raw_items = [item.model_dump() for item in invoice.line_items] or [
                    {"description": "", "quantity": 1.0, "unit_price": 0.0, "amount": 0.0}
                ]
                edited_items_df = st.data_editor(
                    pd.DataFrame(raw_items),
                    num_rows="dynamic",
                    use_container_width=True,
                )

                save_col, cancel_col = st.columns(2)
                with save_col:
                    submitted = st.form_submit_button("💾 Save & Re-validate", type="primary", use_container_width=True)
                with cancel_col:
                    cancelled = st.form_submit_button("Cancel", use_container_width=True)

            if submitted:
                new_items = []
                for _, row in edited_items_df.iterrows():
                    desc = str(row.get("description") or "").strip()
                    amt = _clean_optional_float(row.get("amount"))
                    if desc or amt is not None:
                        new_items.append(
                            LineItem(
                                description=desc or "Unnamed Item",
                                quantity=_clean_optional_float(row.get("quantity")),
                                unit_price=_clean_optional_float(row.get("unit_price")),
                                amount=amt if amt is not None else 0.0,
                            )
                        )
                updated_invoice = InvoiceData(
                    vendor=e_vendor.strip() or None,
                    invoice_number=e_inv_no.strip() or None,
                    date=e_date.strip() or None,
                    line_items=new_items,
                    tax=round(e_tax, 2),
                    total=round(e_total, 2),
                )
                st.session_state["invoice_data"] = updated_invoice
                st.session_state["validation_result"] = validate_invoice(updated_invoice)
                st.session_state["edit_mode"] = False
                st.rerun()

            if cancelled:
                st.session_state["edit_mode"] = False
                st.rerun()

        with st.expander("View validated JSON output"):
            st.json(invoice.model_dump())