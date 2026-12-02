"""Build the DOCX templates in templates/<language>/. Run: python scripts/create_templates.py

Templates use docxtpl (Jinja) syntax plus the filters from app/services/generation/formatting.py:
money(currency), number, date and label(field). Fonts and colors are applied at render time
by the chosen style, so templates only define structure and wording.
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm

ROOT = Path(__file__).resolve().parent.parent / "templates"


# ---------- Building blocks ----------


def new_document() -> Document:
    doc = Document()
    for section in doc.sections:
        section.top_margin = section.bottom_margin = Cm(2.2)
        section.left_margin = section.right_margin = Cm(2.5)
    return doc


def title(doc: Document, text: str, subtitle: str | None = None) -> None:
    doc.add_heading(text, level=1)
    if subtitle:
        doc.add_paragraph(subtitle)


def section(doc: Document, text: str) -> None:
    doc.add_heading(text, level=2)


def para(doc: Document, text: str, align: int | None = None) -> None:
    paragraph = doc.add_paragraph(text)
    if align is not None:
        paragraph.alignment = align


def line(doc: Document, label: str, value: str, when: str | None = None) -> None:
    """'Label: value' paragraph, optionally shown only when a Jinja condition holds."""
    if when:
        doc.add_paragraph(f"{{%p if {when} %}}")
    paragraph = doc.add_paragraph()
    paragraph.add_run(f"{label}: ").bold = True
    paragraph.add_run(value)
    if when:
        doc.add_paragraph("{%p endif %}")


def bullets(doc: Document, collection: str, item_text: str, empty: str | None = None) -> None:
    if empty:
        doc.add_paragraph(f"{{%p if {collection} %}}")
    doc.add_paragraph(f"{{%p for item in {collection} %}}")
    doc.add_paragraph(item_text, style="List Bullet")
    doc.add_paragraph("{%p endfor %}")
    if empty:
        doc.add_paragraph("{%p else %}")
        doc.add_paragraph(empty)
        doc.add_paragraph("{%p endif %}")


def table(doc: Document, headers: list[str], cells: list[str], collection: str) -> None:
    """Table with a header row and one row per item (docxtpl row loop)."""
    grid = doc.add_table(rows=4, cols=len(headers))
    grid.style = "Table Grid"
    for i, header in enumerate(headers):
        grid.rows[0].cells[i].text = header
    grid.rows[1].cells[0].text = f"{{%tr for item in {collection} %}}"
    for i, cell in enumerate(cells):
        grid.rows[2].cells[i].text = cell
    grid.rows[3].cells[0].text = "{%tr endfor %}"


def signature(doc: Document, name: str, detail: str | None = None) -> None:
    doc.add_paragraph("")
    doc.add_paragraph("")
    block = doc.add_paragraph("_________________________________________")
    block.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para(doc, name, WD_ALIGN_PARAGRAPH.CENTER)
    if detail:
        para(doc, detail, WD_ALIGN_PARAGRAPH.CENTER)


def two_signatures(doc: Document, left: str, right: str) -> None:
    doc.add_paragraph("")
    grid = doc.add_table(rows=2, cols=2)
    for i, name in enumerate((left, right)):
        grid.rows[0].cells[i].text = "______________________________"
        grid.rows[1].cells[i].text = name
        for row in grid.rows:
            row.cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER


# ---------- Templates ----------


def employment_declaration(lang: str) -> Document:
    pt = lang == "pt"
    doc = new_document()
    title(doc, "DECLARAÇÃO DE VÍNCULO EMPREGATÍCIO" if pt else "EMPLOYMENT DECLARATION")
    if pt:
        para(
            doc,
            "{{ company_name }}, inscrita no CNPJ sob o nº {{ company_tax_id }}"
            "{% if company_address %}, com sede em {{ company_address }}{% endif %}, "
            "declara, para os devidos fins, que {{ employee_name }}, portador(a) do documento "
            "{{ employee_document }}, {% if end_date %}manteve vínculo com esta empresa de "
            "{{ start_date|date }} a {{ end_date|date }}{% else %}mantém vínculo com esta empresa "
            "desde {{ start_date|date }}{% endif %}, no regime de "
            "{{ contract_type|label('contract_type') }}, exercendo o cargo de {{ position }}"
            "{% if department %} no departamento de {{ department }}{% endif %}.",
        )
    else:
        para(
            doc,
            "{{ company_name }}, registered under tax ID {{ company_tax_id }}"
            "{% if company_address %}, located at {{ company_address }}{% endif %}, "
            "hereby declares that {{ employee_name }}, holder of ID {{ employee_document }}, "
            "{% if end_date %}was employed by this company from {{ start_date|date }} to "
            "{{ end_date|date }}{% else %}has been employed by this company since "
            "{{ start_date|date }}{% endif %} under a {{ contract_type|label('contract_type') }} "
            "agreement, in the position of {{ position }}"
            "{% if department %} in the {{ department }} department{% endif %}.",
        )
    section(doc, "Detalhes do vínculo" if pt else "Employment details")
    line(doc, "Cargo" if pt else "Position", "{{ position }}")
    line(doc, "Departamento" if pt else "Department", "{{ department }}", when="department")
    line(doc, "Data de admissão" if pt else "Start date", "{{ start_date|date }}")
    line(doc, "Data de desligamento" if pt else "End date", "{{ end_date|date }}", when="end_date")
    line(
        doc,
        "Jornada semanal" if pt else "Weekly hours",
        "{{ weekly_hours }} horas" if pt else "{{ weekly_hours }} hours",
        when="weekly_hours",
    )
    line(
        doc,
        "Remuneração mensal" if pt else "Monthly salary",
        "{{ salary|money(currency) }}",
        when="salary",
    )
    para(
        doc,
        "Por ser verdade, firmamos a presente declaração."
        if pt
        else "This declaration is issued at the request of the interested party.",
    )
    para(doc, "{{ city }}, {{ issue_date|date }}.")
    signature(
        doc,
        "{{ signer_name or company_name }}",
        "{% if signer_title %}{{ signer_title }} · {% endif %}{{ company_name }}",
    )
    return doc


def financial_report(lang: str) -> Document:
    pt = lang == "pt"
    doc = new_document()
    title(
        doc,
        "RELATÓRIO FINANCEIRO" if pt else "FINANCIAL REPORT",
        "{{ company_name }}{% if period %} · {{ period }}{% endif %}",
    )
    section(doc, "Resumo" if pt else "Summary")
    line(
        doc,
        "Fornecedor" if pt else "Supplier",
        "{{ supplier }}{% if tax_id %} ({{ tax_id }}){% endif %}",
    )
    line(doc, "Nota fiscal" if pt else "Invoice", "{{ invoice_number }}", when="invoice_number")
    line(doc, "Emissão" if pt else "Issue date", "{{ issue_date|date }}", when="issue_date")
    line(doc, "Vencimento" if pt else "Due date", "{{ due_date|date }}", when="due_date")
    line(doc, "Situação" if pt else "Status", "{{ payment_status|label('payment_status') }}")
    line(
        doc,
        "Forma de pagamento" if pt else "Payment method",
        "{{ payment_method }}",
        when="payment_method",
    )
    line(doc, "Centro de custo" if pt else "Cost center", "{{ cost_center }}", when="cost_center")
    section(doc, "Itens" if pt else "Items")
    doc.add_paragraph("{%p if items %}")
    table(
        doc,
        ["Descrição", "Qtd.", "Valor unit.", "Total"]
        if pt
        else ["Description", "Qty", "Unit price", "Total"],
        [
            "{{ item.description }}",
            "{{ item.quantity|number(0) if item.quantity else '' }}",
            "{{ item.unit_price|money(currency) }}",
            "{{ item.total|money(currency) }}",
        ],
        "items",
    )
    doc.add_paragraph("{%p else %}")
    para(doc, "Nenhum item informado." if pt else "No items listed.")
    doc.add_paragraph("{%p endif %}")
    section(doc, "Valores" if pt else "Amounts")
    line(doc, "Impostos" if pt else "Taxes", "{{ taxes|money(currency) }}", when="taxes")
    line(doc, "Valor total" if pt else "Total amount", "{{ total_amount|money(currency) }}")
    doc.add_paragraph("{%p if notes %}")
    section(doc, "Observações" if pt else "Notes")
    para(doc, "{{ notes }}")
    doc.add_paragraph("{%p endif %}")
    para(
        doc,
        (
            "Elaborado em {{ prepared_on|date }}{% if prepared_by %} por {{ prepared_by }}"
            "{% endif %}."
        )
        if pt
        else (
            "Prepared on {{ prepared_on|date }}{% if prepared_by %} by {{ prepared_by }}"
            "{% endif %}."
        ),
    )
    return doc


def payment_receipt(lang: str) -> Document:
    pt = lang == "pt"
    doc = new_document()
    title(
        doc,
        "RECIBO DE PAGAMENTO" if pt else "PAYMENT RECEIPT",
        ("Valor: {{ amount|money(currency) }}" if pt else "Amount: {{ amount|money(currency) }}"),
    )
    if pt:
        para(
            doc,
            "Recebi(emos) de {{ payer_name }}{% if payer_document %}, documento "
            "{{ payer_document }}{% endif %}, a importância de {{ amount|money(currency) }}, "
            "referente a: {{ description }}",
        )
        para(
            doc,
            "O pagamento foi realizado em {{ payment_date|date }}, via "
            "{{ payment_method|label('payment_method') }}, e pelo qual dou(damos) plena "
            "e geral quitação.",
        )
    else:
        para(
            doc,
            "I/We received from {{ payer_name }}{% if payer_document %}, ID "
            "{{ payer_document }}{% endif %}, the amount of {{ amount|money(currency) }}, "
            "regarding: {{ description }}",
        )
        para(
            doc,
            "Payment was made on {{ payment_date|date }} by "
            "{{ payment_method|label('payment_method') }}, and full discharge is hereby "
            "granted.",
        )
    para(doc, "{{ city }}, {{ issue_date|date }}.")
    signature(doc, "{{ payee_name }}", "{% if payee_document %}{{ payee_document }}{% endif %}")
    return doc


def service_contract(lang: str) -> Document:
    pt = lang == "pt"
    doc = new_document()
    title(doc, "CONTRATO DE PRESTAÇÃO DE SERVIÇOS" if pt else "SERVICE AGREEMENT")
    section(doc, "Partes" if pt else "Parties")
    if pt:
        para(
            doc,
            "CONTRATANTE: {{ contractor_name }}, inscrito(a) sob o nº "
            "{{ contractor_document }}{% if contractor_address %}, com endereço em "
            "{{ contractor_address }}{% endif %}.",
        )
        para(
            doc,
            "CONTRATADA: {{ provider_name }}, inscrita sob o nº {{ provider_document }}"
            "{% if provider_address %}, com endereço em {{ provider_address }}{% endif %}.",
        )
        para(
            doc,
            "As partes acima identificadas celebram o presente contrato, que se regerá "
            "pelas cláusulas a seguir.",
        )
    else:
        para(
            doc,
            "CLIENT: {{ contractor_name }}, registered under no. {{ contractor_document }}"
            "{% if contractor_address %}, located at {{ contractor_address }}{% endif %}.",
        )
        para(
            doc,
            "PROVIDER: {{ provider_name }}, registered under no. {{ provider_document }}"
            "{% if provider_address %}, located at {{ provider_address }}{% endif %}.",
        )
        para(doc, "The parties above enter into this agreement under the following terms.")
    clauses_pt = [
        (
            "Cláusula 1ª – Objeto",
            "A CONTRATADA prestará à CONTRATANTE os seguintes serviços: " "{{ services }}",
        ),
        (
            "Cláusula 2ª – Vigência",
            "Este contrato vigora a partir de {{ start_date|date }}"
            "{% if end_date %} até {{ end_date|date }}"
            "{% else %} por prazo indeterminado{% endif %}.",
        ),
        (
            "Cláusula 3ª – Valor e pagamento",
            "Pelos serviços, a CONTRATANTE pagará "
            "{{ value|money(currency) }}. Condições de pagamento: {{ payment_terms }}",
        ),
        (
            "Cláusula 4ª – Rescisão",
            "Qualquer das partes poderá rescindir este contrato mediante "
            "aviso prévio por escrito de {{ termination_notice_days }} dias.",
        ),
        (
            "Cláusula 5ª – Foro",
            "Fica eleito o foro da comarca de {{ jurisdiction_city }} para "
            "dirimir quaisquer questões oriundas deste contrato.",
        ),
    ]
    clauses_en = [
        (
            "Clause 1 – Scope",
            "The PROVIDER will deliver the following services to the CLIENT: " "{{ services }}",
        ),
        (
            "Clause 2 – Term",
            "This agreement is effective from {{ start_date|date }}"
            "{% if end_date %} until {{ end_date|date }}{% else %} for an indefinite term"
            "{% endif %}.",
        ),
        (
            "Clause 3 – Fees and payment",
            "The CLIENT will pay {{ value|money(currency) }} for the "
            "services. Payment terms: {{ payment_terms }}",
        ),
        (
            "Clause 4 – Termination",
            "Either party may terminate this agreement with "
            "{{ termination_notice_days }} days' written notice.",
        ),
        (
            "Clause 5 – Jurisdiction",
            "The courts of {{ jurisdiction_city }} shall have "
            "jurisdiction over any dispute arising from this agreement.",
        ),
    ]
    for heading, text in clauses_pt if pt else clauses_en:
        section(doc, heading)
        para(doc, text)
    para(
        doc,
        (
            "E, por estarem de acordo, as partes assinam o presente instrumento."
            if pt
            else "In witness whereof, the parties sign this agreement."
        ),
    )
    para(doc, "{{ city }}, {{ signing_date|date }}.")
    two_signatures(
        doc,
        "{{ contractor_name }}\n" + ("CONTRATANTE" if pt else "CLIENT"),
        "{{ provider_name }}\n" + ("CONTRATADA" if pt else "PROVIDER"),
    )
    return doc


def quotation(lang: str) -> Document:
    pt = lang == "pt"
    doc = new_document()
    title(
        doc,
        "ORÇAMENTO {{ quote_number }}" if pt else "QUOTATION {{ quote_number }}",
        "{{ company_name }}{% if company_tax_id %} · {{ company_tax_id }}{% endif %}"
        "{% if company_contact %} · {{ company_contact }}{% endif %}",
    )
    line(
        doc,
        "Cliente" if pt else "Client",
        "{{ client_name }}{% if client_contact %} · {{ client_contact }}{% endif %}",
    )
    line(doc, "Data" if pt else "Date", "{{ issue_date|date }}")
    line(doc, "Válido até" if pt else "Valid until", "{{ valid_until|date }}", when="valid_until")
    section(doc, "Itens" if pt else "Items")
    table(
        doc,
        ["Descrição", "Qtd.", "Valor unit.", "Total"]
        if pt
        else ["Description", "Qty", "Unit price", "Total"],
        [
            "{{ item.description }}",
            "{{ item.quantity|number(0) }}",
            "{{ item.unit_price|money(currency) }}",
            "{{ item.total|money(currency) }}",
        ],
        "items",
    )
    para(doc, "")
    line(doc, "Subtotal", "{{ subtotal|money(currency) }}")
    line(
        doc,
        (
            "Desconto ({{ discount_percent|number(0) }}%)"
            if pt
            else "Discount ({{ discount_percent|number(0) }}%)"
        ),
        "– {{ discount_amount|money(currency) }}",
        when="discount_percent",
    )
    line(doc, "TOTAL", "{{ grand_total|money(currency) }}")
    section(doc, "Condições" if pt else "Terms")
    line(doc, "Pagamento" if pt else "Payment", "{{ payment_terms }}", when="payment_terms")
    line(doc, "Prazo de entrega" if pt else "Delivery", "{{ delivery_time }}", when="delivery_time")
    line(doc, "Observações" if pt else "Notes", "{{ notes }}", when="notes")
    signature(doc, "{{ company_name }}")
    return doc


def payment_reminder(lang: str) -> Document:
    pt = lang == "pt"
    doc = new_document()
    title(
        doc,
        "NOTIFICAÇÃO DE COBRANÇA" if pt else "PAYMENT REMINDER",
        "{{ creditor_name }}{% if creditor_tax_id %} · {{ creditor_tax_id }}{% endif %}",
    )
    para(doc, "{% if city %}{{ city }}, {% endif %}{{ issue_date|date }}.")
    para(
        doc,
        (
            "A/C: {{ debtor_name }}{% if debtor_document %} ({{ debtor_document }}){% endif %}"
            if pt
            else "To: {{ debtor_name }}{% if debtor_document %} ({{ debtor_document }}){% endif %}"
        ),
    )
    if pt:
        para(
            doc,
            "Prezado(a), identificamos que o pagamento da fatura nº {{ invoice_number }}, "
            "com vencimento em {{ original_due_date|date }}, no valor de "
            "{{ amount|money(currency) }}, ainda não foi registrado"
            "{% if days_overdue %} ({{ days_overdue }} dias em atraso){% endif %}.",
        )
    else:
        para(
            doc,
            "Dear customer, our records show that invoice no. {{ invoice_number }}, due on "
            "{{ original_due_date|date }}, in the amount of {{ amount|money(currency) }}, "
            "has not been paid yet"
            "{% if days_overdue %} ({{ days_overdue }} days overdue){% endif %}.",
        )
    section(doc, "Valores" if pt else "Amount due")
    line(doc, "Valor original" if pt else "Original amount", "{{ amount|money(currency) }}")
    line(
        doc,
        (
            "Multa ({{ late_fee_percent|number(0) }}%)"
            if pt
            else "Late fee ({{ late_fee_percent|number(0) }}%)"
        ),
        "{{ late_fee|money(currency) }}",
        when="late_fee",
    )
    line(doc, "Total a pagar" if pt else "Total due", "{{ total_due|money(currency) }}")
    line(
        doc,
        "Novo vencimento" if pt else "New due date",
        "{{ new_due_date|date }}",
        when="new_due_date",
    )
    section(doc, "Como pagar" if pt else "How to pay")
    para(doc, "{{ payment_instructions }}")
    para(
        doc,
        (
            "Caso o pagamento já tenha sido efetuado, por favor desconsidere este aviso."
            if pt
            else "If you have already paid, please disregard this notice."
        ),
    )
    para(doc, ("Atenciosamente," if pt else "Sincerely,"))
    para(doc, "{{ creditor_name }}{% if creditor_contact %} · {{ creditor_contact }}{% endif %}")
    return doc


def meeting_minutes(lang: str) -> Document:
    pt = lang == "pt"
    doc = new_document()
    title(doc, "ATA DE REUNIÃO" if pt else "MEETING MINUTES", "{{ organization }} · {{ title }}")
    line(
        doc,
        "Data" if pt else "Date",
        "{{ meeting_date|date }}{% if start_time %}, {{ start_time }}"
        "{% if end_time %}–{{ end_time }}{% endif %}{% endif %}",
    )
    line(doc, "Local" if pt else "Location", "{{ location }}", when="location")
    line(doc, "Condução" if pt else "Facilitator", "{{ facilitator }}", when="facilitator")
    section(doc, "Participantes" if pt else "Participants")
    bullets(doc, "participants", "{{ item }}")
    doc.add_paragraph("{%p if agenda %}")
    section(doc, "Pauta" if pt else "Agenda")
    bullets(doc, "agenda", "{{ item }}")
    doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{%p if discussion %}")
    section(doc, "Discussão" if pt else "Discussion")
    para(doc, "{{ discussion }}")
    doc.add_paragraph("{%p endif %}")
    section(doc, "Decisões" if pt else "Decisions")
    bullets(
        doc,
        "decisions",
        "{{ item }}",
        empty="Nenhuma decisão registrada." if pt else "No decisions recorded.",
    )
    doc.add_paragraph("{%p if action_items %}")
    section(doc, "Encaminhamentos" if pt else "Action items")
    table(
        doc,
        ["Tarefa", "Responsável", "Prazo"] if pt else ["Task", "Owner", "Due date"],
        ["{{ item.task }}", "{{ item.owner or '' }}", "{{ item.due_date|date }}"],
        "action_items",
    )
    doc.add_paragraph("{%p endif %}")
    return doc


BUILDERS = {
    "employment_declaration": employment_declaration,
    "financial_report": financial_report,
    "payment_receipt": payment_receipt,
    "service_contract": service_contract,
    "quotation": quotation,
    "payment_reminder": payment_reminder,
    "meeting_minutes": meeting_minutes,
}


def main() -> None:
    for lang in ("pt", "en"):
        folder = ROOT / lang
        folder.mkdir(parents=True, exist_ok=True)
        for name, build in BUILDERS.items():
            build(lang).save(folder / f"{name}.docx")
    print(f"{len(BUILDERS) * 2} templates written to {ROOT}")


if __name__ == "__main__":
    main()
