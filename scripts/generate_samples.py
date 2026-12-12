import json
from pathlib import Path
from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont

SAMPLES_DIR = Path("data/samples")
GROUND_TRUTH_PATH = Path("data/ground_truth.json")


def get_font(size: int, mono: bool = False):
    """Load a clean Windows font with a safe fallback."""
    candidates = (
        ["C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf"]
        if mono
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default(size=size)


# 15 invoices across 5 layouts (3 per layout).
# Deliberate errors: inv_01, inv_05, inv_09, inv_13 (bad totals), inv_15 (missing invoice_number).
INVOICES = [
    # --- Layout 1: Corporate Classic PDF ---
    {
        "id": "inv_01",
        "layout": "corporate_pdf",
        "ext": "pdf",
        "vendor": "ACME Supplies",
        "invoice_number": "INV-2041",
        "date": "2026-11-18",
        "raw_date": "2026-11-18",
        "line_items": [
            {"description": "Widgets", "quantity": 4, "unit_price": 10.00, "amount": 40.00},
            {"description": "Cables", "quantity": 2, "unit_price": 7.50, "amount": 15.00},
        ],
        "tax": 5.50,
        "total": 62.00,  # Deliberate mismatch: 40 + 15 + 5.50 = 60.50
        "expected_issues": ["sum_mismatch"],
    },
    {
        "id": "inv_02",
        "layout": "corporate_pdf",
        "ext": "pdf",
        "vendor": "Apex Cloud Services",
        "invoice_number": "INV-2042",
        "date": "2026-11-20",
        "raw_date": "2026-11-20",
        "line_items": [
            {"description": "Compute Cluster (Hours)", "quantity": 10, "unit_price": 12.50, "amount": 125.00},
            {"description": "Object Storage TB", "quantity": 2, "unit_price": 25.00, "amount": 50.00},
        ],
        "tax": 17.50,
        "total": 192.50,
        "expected_issues": [],
    },
    {
        "id": "inv_03",
        "layout": "corporate_pdf",
        "ext": "pdf",
        "vendor": "Vanguard Office Depot",
        "invoice_number": "INV-2043",
        "date": "2026-11-22",
        "raw_date": "2026-11-22",
        "line_items": [
            {"description": "Ergonomic Chair", "quantity": 2, "unit_price": 180.00, "amount": 360.00},
            {"description": "Desk Lamp", "quantity": 3, "unit_price": 30.00, "amount": 90.00},
            {"description": "A4 Paper Ream", "quantity": 5, "unit_price": 6.00, "amount": 30.00},
        ],
        "tax": 48.00,
        "total": 528.00,
        "expected_issues": [],
    },
    # --- Layout 2: Minimalist Modern PDF ---
    {
        "id": "inv_04",
        "layout": "minimalist_pdf",
        "ext": "pdf",
        "vendor": "Nordic Design Studio",
        "invoice_number": "ND-881",
        "date": "2026-10-05",
        "raw_date": "05 Oct 2026",
        "line_items": [
            {"description": "UI Wireframe Package", "quantity": 1, "unit_price": 450.00, "amount": 450.00},
            {"description": "Brand Icon Set", "quantity": 1, "unit_price": 150.00, "amount": 150.00},
        ],
        "tax": 60.00,
        "total": 660.00,
        "expected_issues": [],
    },
    {
        "id": "inv_05",
        "layout": "minimalist_pdf",
        "ext": "pdf",
        "vendor": "PixelCraft Labs",
        "invoice_number": "PC-309",
        "date": "2026-10-14",
        "raw_date": "14 Oct 2026",
        "line_items": [
            {"description": "Landing Page Audit", "quantity": 1, "unit_price": 200.00, "amount": 200.00},
            {"description": "SEO Technical Fix", "quantity": 2, "unit_price": 75.00, "amount": 150.00},
        ],
        "tax": 35.00,
        "total": 400.00,  # Deliberate mismatch: 200 + 150 + 35 = 385.00
        "expected_issues": ["sum_mismatch"],
    },
    {
        "id": "inv_06",
        "layout": "minimalist_pdf",
        "ext": "pdf",
        "vendor": "BrightPath Consulting",
        "invoice_number": "BP-112",
        "date": "2026-10-29",
        "raw_date": "29 Oct 2026",
        "line_items": [
            {"description": "Security Review", "quantity": 4, "unit_price": 100.00, "amount": 400.00},
        ],
        "tax": 40.00,
        "total": 440.00,
        "expected_issues": [],
    },
    # --- Layout 3: Thermal POS Receipt PNG ---
    {
        "id": "inv_07",
        "layout": "thermal_receipt_png",
        "ext": "png",
        "vendor": "Metro Hardware Mart",
        "invoice_number": "RCP-501",
        "date": "2026-11-01",
        "raw_date": "2026-11-01",
        "line_items": [
            {"description": "HDMI Cable 2m", "quantity": 2, "unit_price": 12.00, "amount": 24.00},
            {"description": "Surge Protector", "quantity": 1, "unit_price": 22.00, "amount": 22.00},
        ],
        "tax": 4.60,
        "total": 50.60,
        "expected_issues": [],
    },
    {
        "id": "inv_08",
        "layout": "thermal_receipt_png",
        "ext": "png",
        "vendor": "City Bean Roasters",
        "invoice_number": "RCP-502",
        "date": "2026-11-03",
        "raw_date": "2026-11-03",
        "line_items": [
            {"description": "Espresso Beans 1kg", "quantity": 2, "unit_price": 18.00, "amount": 36.00},
            {"description": "Paper Filters Pack", "quantity": 3, "unit_price": 4.00, "amount": 12.00},
        ],
        "tax": 2.40,
        "total": 50.40,
        "expected_issues": [],
    },
    {
        "id": "inv_09",
        "layout": "thermal_receipt_png",
        "ext": "png",
        "vendor": "QuickPrint Express",
        "invoice_number": "RCP-503",
        "date": "2026-11-07",
        "raw_date": "2026-11-07",
        "line_items": [
            {"description": "Color Brochures", "quantity": 50, "unit_price": 0.50, "amount": 25.00},
            {"description": "Spiral Binding", "quantity": 5, "unit_price": 3.00, "amount": 15.00},
        ],
        "tax": 4.00,
        "total": 49.00,  # Deliberate mismatch: 25 + 15 + 4 = 44.00
        "expected_issues": ["sum_mismatch"],
    },
    # --- Layout 4: Freelancer Bill PNG ---
    {
        "id": "inv_10",
        "layout": "freelancer_bill_png",
        "ext": "png",
        "vendor": "Karan Mehta Analytics",
        "invoice_number": "KM-2026-01",
        "date": "2026-09-15",
        "raw_date": "15/09/2026",
        "line_items": [
            {"description": "SQL Pipeline Setup", "quantity": 5, "unit_price": 60.00, "amount": 300.00},
            {"description": "Dashboard QA", "quantity": 2, "unit_price": 50.00, "amount": 100.00},
        ],
        "tax": 20.00,
        "total": 420.00,
        "expected_issues": [],
    },
    {
        "id": "inv_11",
        "layout": "freelancer_bill_png",
        "ext": "png",
        "vendor": "Elena Rostova Copywriting",
        "invoice_number": "ER-2026-09",
        "date": "2026-09-21",
        "raw_date": "21/09/2026",
        "line_items": [
            {"description": "Product Case Study", "quantity": 2, "unit_price": 120.00, "amount": 240.00},
            {"description": "Release Notes", "quantity": 1, "unit_price": 80.00, "amount": 80.00},
        ],
        "tax": 16.00,
        "total": 336.00,
        "expected_issues": [],
    },
    {
        "id": "inv_12",
        "layout": "freelancer_bill_png",
        "ext": "png",
        "vendor": "DevForge Contractors",
        "invoice_number": "DF-774",
        "date": "2026-09-28",
        "raw_date": "28/09/2026",
        "line_items": [
            {"description": "API Integration", "quantity": 6, "unit_price": 85.00, "amount": 510.00},
            {"description": "Unit Test Suite", "quantity": 3, "unit_price": 70.00, "amount": 210.00},
        ],
        "tax": 72.00,
        "total": 792.00,
        "expected_issues": [],
    },
    # --- Layout 5: Plain-Text / Email Invoice TXT ---
    {
        "id": "inv_13",
        "layout": "plain_text_txt",
        "ext": "txt",
        "vendor": "SwiftLogistics Freight",
        "invoice_number": "SL-9012",
        "date": "2026-12-01",
        "raw_date": "2026-12-01",
        "line_items": [
            {"description": "Express Pallet Delivery", "quantity": 2, "unit_price": 95.00, "amount": 190.00},
            {"description": "Fuel Surcharge", "quantity": 1, "unit_price": 25.00, "amount": 25.00},
        ],
        "tax": 15.00,
        "total": 245.00,  # Deliberate mismatch: 190 + 25 + 15 = 230.00
        "expected_issues": ["sum_mismatch"],
    },
    {
        "id": "inv_14",
        "layout": "plain_text_txt",
        "ext": "txt",
        "vendor": "GreenLeaf Catering",
        "invoice_number": "GL-441",
        "date": "2026-12-04",
        "raw_date": "2026-12-04",
        "line_items": [
            {"description": "Team Lunch Boxes", "quantity": 15, "unit_price": 12.00, "amount": 180.00},
            {"description": "Beverage Crate", "quantity": 2, "unit_price": 20.00, "amount": 40.00},
        ],
        "tax": 11.00,
        "total": 231.00,
        "expected_issues": [],
    },
    {
        "id": "inv_15",
        "layout": "plain_text_txt",
        "ext": "txt",
        "vendor": "Local IT Repair Hub",
        "invoice_number": None,  # Deliberate missing field edge case
        "date": "2026-12-08",
        "raw_date": "2026-12-08",
        "line_items": [
            {"description": "SSD Upgrade 512GB", "quantity": 1, "unit_price": 75.00, "amount": 75.00},
            {"description": "OS Reinstall Labor", "quantity": 1, "unit_price": 35.00, "amount": 35.00},
        ],
        "tax": 11.00,
        "total": 121.00,
        "expected_issues": ["missing_field"],
    },
]


def render_corporate_pdf(inv: dict, filepath: Path):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, inv["vendor"], new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, f"Invoice No: {inv['invoice_number']}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, f"Date: {inv['raw_date']}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # Table Header
    pdf.set_fill_color(230, 235, 245)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(90, 9, "Description", border=1, fill=True)
    pdf.cell(25, 9, "Qty", border=1, align="R", fill=True)
    pdf.cell(35, 9, "Unit Price", border=1, align="R", fill=True)
    pdf.cell(35, 9, "Amount", border=1, align="R", fill=True, new_x="LMARGIN", new_y="NEXT")

    # Line Items
    pdf.set_font("Helvetica", "", 11)
    for item in inv["line_items"]:
        pdf.cell(90, 8, item["description"], border=1)
        pdf.cell(25, 8, str(item["quantity"]), border=1, align="R")
        pdf.cell(35, 8, f"{item['unit_price']:.2f}", border=1, align="R")
        pdf.cell(35, 8, f"{item['amount']:.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.cell(150, 8, "Tax:", align="R")
    pdf.cell(35, 8, f"{inv['tax']:.2f}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(150, 9, "Total:", align="R")
    pdf.cell(35, 9, f"{inv['total']:.2f}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(filepath))


def render_minimalist_pdf(inv: dict, filepath: Path):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, f"INVOICE  |  {inv['vendor']}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Ref #: {inv['invoice_number']}    Issued: {inv['raw_date']}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(110, 7, "ITEM")
    pdf.cell(25, 7, "QTY", align="R")
    pdf.cell(45, 7, "LINE TOTAL", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.line(10, pdf.get_y(), 190, pdf.get_y())
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 10)
    for item in inv["line_items"]:
        pdf.cell(110, 7, f"{item['description']} (@ {item['unit_price']:.2f})")
        pdf.cell(25, 7, str(item["quantity"]), align="R")
        pdf.cell(45, 7, f"${item['amount']:.2f}", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(5)
    pdf.line(10, pdf.get_y(), 190, pdf.get_y())
    pdf.ln(3)
    pdf.cell(135, 7, "Tax", align="R")
    pdf.cell(45, 7, f"${inv['tax']:.2f}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(135, 9, "Amount Due", align="R")
    pdf.cell(45, 9, f"${inv['total']:.2f}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(filepath))


def render_thermal_receipt_png(inv: dict, filepath: Path):
    img = Image.new("RGB", (460, 520), color=(252, 252, 248))
    draw = ImageDraw.Draw(img)
    font_title = get_font(20, mono=True)
    font_body = get_font(15, mono=True)

    y = 25
    draw.text((25, y), inv["vendor"].upper(), fill=(20, 20, 20), font=font_title)
    y += 34
    draw.text((25, y), "-" * 38, fill=(80, 80, 80), font=font_body)
    y += 24
    draw.text((25, y), f"RECEIPT #: {inv['invoice_number']}", fill=(20, 20, 20), font=font_body)
    y += 24
    draw.text((25, y), f"DATE:      {inv['raw_date']}", fill=(20, 20, 20), font=font_body)
    y += 28
    draw.text((25, y), "-" * 38, fill=(80, 80, 80), font=font_body)
    y += 26

    for item in inv["line_items"]:
        line = f"{item['description']} x{item['quantity']}"
        draw.text((25, y), f"{line:<27} {item['amount']:>8.2f}", fill=(20, 20, 20), font=font_body)
        y += 26

    y += 10
    draw.text((25, y), "-" * 38, fill=(80, 80, 80), font=font_body)
    y += 26
    draw.text((25, y), f"{'TAX':<27} {inv['tax']:>8.2f}", fill=(20, 20, 20), font=font_body)
    y += 28
    draw.text((25, y), f"{'TOTAL':<27} {inv['total']:>8.2f}", fill=(0, 0, 0), font=font_title)
    img.save(filepath)


def render_freelancer_bill_png(inv: dict, filepath: Path):
    img = Image.new("RGB", (760, 500), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    font_h1 = get_font(26, mono=False)
    font_b = get_font(18, mono=False)

    draw.rectangle([(0, 0), (760, 75)], fill=(30, 58, 138))
    draw.text((30, 22), inv["vendor"], fill=(255, 255, 255), font=font_h1)
    draw.text((540, 26), "INVOICE", fill=(219, 234, 254), font=font_h1)

    y = 100
    draw.text((30, y), f"Invoice Number: {inv['invoice_number']}", fill=(30, 30, 30), font=font_b)
    draw.text((480, y), f"Date: {inv['raw_date']}", fill=(30, 30, 30), font=font_b)
    y += 50

    draw.line([(30, y), (730, y)], fill=(180, 180, 180), width=2)
    y += 12
    draw.text((30, y), "Service Description", fill=(80, 80, 80), font=font_b)
    draw.text((400, y), "Qty", fill=(80, 80, 80), font=font_b)
    draw.text((490, y), "Rate", fill=(80, 80, 80), font=font_b)
    draw.text((620, y), "Amount", fill=(80, 80, 80), font=font_b)
    y += 32
    draw.line([(30, y), (730, y)], fill=(180, 180, 180), width=1)
    y += 14

    for item in inv["line_items"]:
        draw.text((30, y), item["description"], fill=(20, 20, 20), font=font_b)
        draw.text((400, y), str(item["quantity"]), fill=(20, 20, 20), font=font_b)
        draw.text((490, y), f"${item['unit_price']:.2f}", fill=(20, 20, 20), font=font_b)
        draw.text((620, y), f"${item['amount']:.2f}", fill=(20, 20, 20), font=font_b)
        y += 34

    y += 20
    draw.line([(450, y), (730, y)], fill=(150, 150, 150), width=1)
    y += 14
    draw.text((460, y), f"Tax:    ${inv['tax']:.2f}", fill=(20, 20, 20), font=font_b)
    y += 34
    draw.text((460, y), f"TOTAL:  ${inv['total']:.2f}", fill=(0, 0, 0), font=font_h1)
    img.save(filepath)


def render_plain_text_txt(inv: dict, filepath: Path):
    lines = [
        f"From: Billing Dept - {inv['vendor']}",
        "Subject: Invoice for Recent Order",
        "",
        f"Vendor: {inv['vendor']}",
    ]
    if inv["invoice_number"]:
        lines.append(f"Invoice #: {inv['invoice_number']}")
    lines.append(f"Invoice Date: {inv['raw_date']}")
    lines.append("")
    lines.append("Items:")
    for item in inv["line_items"]:
        lines.append(
            f"- {item['description']} x {item['quantity']} "
            f"(@ {item['unit_price']:.2f}) = {item['amount']:.2f}"
        )
    lines.extend([
        "",
        f"Tax: {inv['tax']:.2f}",
        f"Grand Total: {inv['total']:.2f}",
    ])
    filepath.write_text("\n".join(lines), encoding="utf-8")


def main():
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    renderers = {
        "corporate_pdf": render_corporate_pdf,
        "minimalist_pdf": render_minimalist_pdf,
        "thermal_receipt_png": render_thermal_receipt_png,
        "freelancer_bill_png": render_freelancer_bill_png,
        "plain_text_txt": render_plain_text_txt,
    }

    ground_truth_records = []
    for inv in INVOICES:
        suffix = "_err" if inv["expected_issues"] else ""
        filename = f"{inv['id']}_{inv['layout']}{suffix}.{inv['ext']}"
        filepath = SAMPLES_DIR / filename
        renderers[inv["layout"]](inv, filepath)

        ground_truth_records.append({
            "filename": filename,
            "layout": inv["layout"],
            "expected_issues": inv["expected_issues"],
            "ground_truth": {
                "vendor": inv["vendor"],
                "invoice_number": inv["invoice_number"],
                "date": inv["date"],
                "line_items": inv["line_items"],
                "tax": inv["tax"],
                "total": inv["total"],
            },
        })

    GROUND_TRUTH_PATH.write_text(json.dumps(ground_truth_records, indent=2), encoding="utf-8")
    print(f"Generated {len(ground_truth_records)} sample invoices in {SAMPLES_DIR}")
    print(f"Saved ground truth to {GROUND_TRUTH_PATH}")


if __name__ == "__main__":
    main()