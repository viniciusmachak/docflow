"""Build the DOCX templates in templates/. Run: python scripts/create_templates.py"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def employment_declaration() -> Document:
    doc = Document()
    title = doc.add_heading("EMPLOYMENT DECLARATION", level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(
        "{{ company_name }}, registered under tax id {{ company_tax_id }}"
        "{% if company_address %}, located at {{ company_address }}{% endif %}, "
        "declares for all due purposes that {{ employee_name }}, holder of document "
        "{{ employee_document }}, has been employed by this company since {{ start_date }}, "
        "holding the position of {{ position }}"
        "{% if salary %}, with a monthly salary of {{ '%.2f'|format(salary) }}{% endif %}."
    )
    doc.add_paragraph("This declaration is issued at the request of the interested party.")
    doc.add_paragraph("{{ city }}, {{ issue_date }}.")
    doc.add_paragraph("")
    signature = doc.add_paragraph("______________________________\n{{ company_name }}")
    signature.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return doc


def financial_report() -> Document:
    doc = Document()
    doc.add_heading("FINANCIAL REPORT", level=1)
    doc.add_paragraph("Company: {{ company_name }}")
    doc.add_paragraph("Prepared on: {{ prepared_on }}")
    doc.add_heading("Invoice summary", level=2)
    doc.add_paragraph("Supplier: {{ supplier }}{% if tax_id %} (tax id {{ tax_id }}){% endif %}")
    doc.add_paragraph("Invoice number: {{ invoice_number or 'N/A' }}")
    doc.add_paragraph("Issue date: {{ issue_date or 'N/A' }}")
    doc.add_paragraph("Due date: {{ due_date or 'N/A' }}")
    doc.add_paragraph("Total amount: {{ currency }} {{ '%.2f'|format(total_amount) }}")
    doc.add_heading("Items", level=2)
    doc.add_paragraph("{%p if items %}")
    doc.add_paragraph("{%p for item in items %}")
    doc.add_paragraph(
        "• {{ item.description }}"
        "{% if item.total is not none %}: {{ currency }} {{ '%.2f'|format(item.total) }}{% endif %}"
    )
    doc.add_paragraph("{%p endfor %}")
    doc.add_paragraph("{%p else %}")
    doc.add_paragraph("No items listed.")
    doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{%p if notes %}")
    doc.add_heading("Notes", level=2)
    doc.add_paragraph("{{ notes }}")
    doc.add_paragraph("{%p endif %}")
    return doc


def main() -> None:
    TEMPLATES_DIR.mkdir(exist_ok=True)
    employment_declaration().save(TEMPLATES_DIR / "employment_declaration.docx")
    financial_report().save(TEMPLATES_DIR / "financial_report.docx")
    print(f"Templates written to {TEMPLATES_DIR}")


if __name__ == "__main__":
    main()
