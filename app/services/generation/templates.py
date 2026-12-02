"""Registry of document templates: the data each one requires, its category and sample data.

Field metadata in `json_schema_extra` is read by the web form:
- group: section the field belongs to
- multiline: render as a text area
"""

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, computed_field

Currency = Literal["BRL", "USD", "EUR"]


def _field(*, group: str, multiline: bool = False, **kwargs: Any) -> Any:
    extra: dict[str, Any] = {"group": group}
    if multiline:
        extra["multiline"] = True
    return Field(json_schema_extra=extra, **kwargs)


# ---------- Employment declaration ----------


class EmploymentDeclarationData(BaseModel):
    company_name: str = _field(group="company", min_length=1)
    company_tax_id: str = _field(group="company", min_length=1)
    company_address: str | None = _field(group="company", default=None)
    employee_name: str = _field(group="employee", min_length=1)
    employee_document: str = _field(group="employee", min_length=1)
    position: str = _field(group="employee", min_length=1)
    department: str | None = _field(group="employee", default=None)
    contract_type: Literal["clt", "pj", "internship", "temporary"] = _field(
        group="employee", default="clt"
    )
    start_date: date = _field(group="employee")
    end_date: date | None = _field(group="employee", default=None)
    weekly_hours: int | None = _field(group="employee", default=None, ge=1, le=80)
    salary: float | None = _field(group="employee", default=None, ge=0)
    currency: Currency = _field(group="employee", default="BRL")
    signer_name: str | None = _field(group="signature", default=None)
    signer_title: str | None = _field(group="signature", default=None)
    city: str = _field(group="signature", min_length=1)
    issue_date: date = _field(group="signature")


# ---------- Financial report ----------


class ReportItem(BaseModel):
    description: str = Field(min_length=1)
    quantity: float | None = None
    unit_price: float | None = None
    total: float | None = None


class FinancialReportData(BaseModel):
    company_name: str = _field(group="report", min_length=1)
    period: str | None = _field(group="report", default=None)
    prepared_by: str | None = _field(group="report", default=None)
    prepared_on: date = _field(group="report")
    supplier: str = _field(group="invoice", min_length=1)
    tax_id: str | None = _field(group="invoice", default=None)
    invoice_number: str | None = _field(group="invoice", default=None)
    issue_date: date | None = _field(group="invoice", default=None)
    due_date: date | None = _field(group="invoice", default=None)
    payment_status: Literal["pending", "paid", "overdue"] = _field(
        group="invoice", default="pending"
    )
    payment_method: str | None = _field(group="invoice", default=None)
    cost_center: str | None = _field(group="invoice", default=None)
    currency: Currency = _field(group="values", default="BRL")
    items: list[ReportItem] = _field(group="values", default=[])
    taxes: float | None = _field(group="values", default=None, ge=0)
    total_amount: float = _field(group="values", ge=0)
    notes: str | None = _field(group="notes", default=None, multiline=True)


# ---------- Payment receipt ----------


class PaymentReceiptData(BaseModel):
    payee_name: str = _field(group="payee", min_length=1)
    payee_document: str | None = _field(group="payee", default=None)
    payer_name: str = _field(group="payer", min_length=1)
    payer_document: str | None = _field(group="payer", default=None)
    amount: float = _field(group="payment", gt=0)
    currency: Currency = _field(group="payment", default="BRL")
    description: str = _field(group="payment", min_length=1, multiline=True)
    payment_method: Literal["pix", "bank_transfer", "cash", "card", "boleto"] = _field(
        group="payment", default="pix"
    )
    payment_date: date = _field(group="payment")
    city: str = _field(group="signature", min_length=1)
    issue_date: date = _field(group="signature")


# ---------- Service contract ----------


class ServiceContractData(BaseModel):
    contractor_name: str = _field(group="contractor", min_length=1)
    contractor_document: str = _field(group="contractor", min_length=1)
    contractor_address: str | None = _field(group="contractor", default=None)
    provider_name: str = _field(group="provider", min_length=1)
    provider_document: str = _field(group="provider", min_length=1)
    provider_address: str | None = _field(group="provider", default=None)
    services: str = _field(group="terms", min_length=1, multiline=True)
    start_date: date = _field(group="terms")
    end_date: date | None = _field(group="terms", default=None)
    value: float = _field(group="terms", gt=0)
    currency: Currency = _field(group="terms", default="BRL")
    payment_terms: str = _field(group="terms", min_length=1, multiline=True)
    termination_notice_days: int = _field(group="terms", default=30, ge=0, le=365)
    jurisdiction_city: str = _field(group="signature", min_length=1)
    city: str = _field(group="signature", min_length=1)
    signing_date: date = _field(group="signature")


# ---------- Quotation ----------


class QuoteItem(BaseModel):
    description: str = Field(min_length=1)
    quantity: float = Field(gt=0)
    unit_price: float = Field(ge=0)

    @computed_field
    @property
    def total(self) -> float:
        return round(self.quantity * self.unit_price, 2)


class QuotationData(BaseModel):
    company_name: str = _field(group="company", min_length=1)
    company_tax_id: str | None = _field(group="company", default=None)
    company_contact: str | None = _field(group="company", default=None)
    client_name: str = _field(group="client", min_length=1)
    client_contact: str | None = _field(group="client", default=None)
    quote_number: str = _field(group="quote", min_length=1)
    issue_date: date = _field(group="quote")
    valid_until: date | None = _field(group="quote", default=None)
    currency: Currency = _field(group="items", default="BRL")
    items: list[QuoteItem] = _field(group="items", min_length=1)
    discount_percent: float = _field(group="items", default=0, ge=0, le=100)
    payment_terms: str | None = _field(group="conditions", default=None)
    delivery_time: str | None = _field(group="conditions", default=None)
    notes: str | None = _field(group="conditions", default=None, multiline=True)

    @computed_field
    @property
    def subtotal(self) -> float:
        return round(sum(item.total for item in self.items), 2)

    @computed_field
    @property
    def discount_amount(self) -> float:
        return round(self.subtotal * self.discount_percent / 100, 2)

    @computed_field
    @property
    def grand_total(self) -> float:
        return round(self.subtotal - self.discount_amount, 2)


# ---------- Payment reminder ----------


class PaymentReminderData(BaseModel):
    creditor_name: str = _field(group="creditor", min_length=1)
    creditor_tax_id: str | None = _field(group="creditor", default=None)
    creditor_contact: str | None = _field(group="creditor", default=None)
    debtor_name: str = _field(group="debtor", min_length=1)
    debtor_document: str | None = _field(group="debtor", default=None)
    invoice_number: str = _field(group="debt", min_length=1)
    original_due_date: date = _field(group="debt")
    amount: float = _field(group="debt", gt=0)
    currency: Currency = _field(group="debt", default="BRL")
    late_fee_percent: float = _field(group="debt", default=2, ge=0, le=100)
    payment_instructions: str = _field(group="payment", min_length=1, multiline=True)
    new_due_date: date | None = _field(group="payment", default=None)
    city: str | None = _field(group="signature", default=None)
    issue_date: date = _field(group="signature")

    @computed_field
    @property
    def days_overdue(self) -> int:
        return max((self.issue_date - self.original_due_date).days, 0)

    @computed_field
    @property
    def late_fee(self) -> float:
        return round(self.amount * self.late_fee_percent / 100, 2) if self.days_overdue else 0.0

    @computed_field
    @property
    def total_due(self) -> float:
        return round(self.amount + self.late_fee, 2)


# ---------- Meeting minutes ----------


class ActionItem(BaseModel):
    task: str = Field(min_length=1)
    owner: str | None = None
    due_date: date | None = None


class MeetingMinutesData(BaseModel):
    organization: str = _field(group="meeting", min_length=1)
    title: str = _field(group="meeting", min_length=1)
    meeting_date: date = _field(group="meeting")
    start_time: str | None = _field(group="meeting", default=None, pattern=r"^\d{2}:\d{2}$")
    end_time: str | None = _field(group="meeting", default=None, pattern=r"^\d{2}:\d{2}$")
    location: str | None = _field(group="meeting", default=None)
    facilitator: str | None = _field(group="meeting", default=None)
    participants: list[str] = _field(group="people", min_length=1)
    agenda: list[str] = _field(group="content", default=[])
    discussion: str | None = _field(group="content", default=None, multiline=True)
    decisions: list[str] = _field(group="content", default=[])
    action_items: list[ActionItem] = _field(group="actions", default=[])


# ---------- Registry ----------


@dataclass(frozen=True)
class TemplateDefinition:
    name: str
    filename: str
    category: str
    description: str
    schema: type[BaseModel]
    example: dict[str, Any]


LANGUAGES = ("pt", "en")
STYLES = ("classic", "modern", "minimal")

TEMPLATES: dict[str, TemplateDefinition] = {
    t.name: t
    for t in (
        TemplateDefinition(
            name="employment_declaration",
            filename="employment_declaration.docx",
            category="hr",
            description="Declaration confirming an employee's position and employment details.",
            schema=EmploymentDeclarationData,
            example={
                "company_name": "Acme Indústria S.A.",
                "company_tax_id": "12.345.678/0001-99",
                "company_address": "Av. Paulista, 1000, São Paulo - SP",
                "employee_name": "Maria Silva",
                "employee_document": "123.456.789-00",
                "position": "Analista contábil",
                "department": "Financeiro",
                "contract_type": "clt",
                "start_date": "2024-03-01",
                "weekly_hours": 40,
                "salary": 5500.0,
                "signer_name": "Carlos Souza",
                "signer_title": "Gerente de RH",
                "city": "São Paulo",
                "issue_date": "2026-12-02",
            },
        ),
        TemplateDefinition(
            name="financial_report",
            filename="financial_report.docx",
            category="finance",
            description="Financial summary of an invoice: supplier, amounts, items and due dates.",
            schema=FinancialReportData,
            example={
                "company_name": "Acme Indústria S.A.",
                "period": "Dezembro/2026",
                "prepared_by": "Ana Costa",
                "prepared_on": "2026-12-02",
                "supplier": "Papelaria Central Ltda",
                "tax_id": "98.765.432/0001-10",
                "invoice_number": "1024",
                "issue_date": "2026-12-01",
                "due_date": "2026-12-31",
                "payment_status": "pending",
                "payment_method": "Boleto",
                "cost_center": "Administrativo",
                "items": [
                    {
                        "description": "Resmas de papel A4",
                        "quantity": 50,
                        "unit_price": 25,
                        "total": 1250,
                    },
                    {"description": "Toner", "quantity": 1, "unit_price": 250, "total": 250},
                ],
                "taxes": 135.0,
                "total_amount": 1500.0,
                "notes": "Compra recorrente de material de escritório.",
            },
        ),
        TemplateDefinition(
            name="payment_receipt",
            filename="payment_receipt.docx",
            category="finance",
            description="Receipt confirming that a payment was received.",
            schema=PaymentReceiptData,
            example={
                "payee_name": "João Pereira",
                "payee_document": "987.654.321-00",
                "payer_name": "Acme Indústria S.A.",
                "payer_document": "12.345.678/0001-99",
                "amount": 2800.0,
                "description": "Serviços de manutenção elétrica realizados em novembro de 2026.",
                "payment_method": "pix",
                "payment_date": "2026-12-01",
                "city": "São Paulo",
                "issue_date": "2026-12-02",
            },
        ),
        TemplateDefinition(
            name="service_contract",
            filename="service_contract.docx",
            category="legal",
            description="Service agreement between a contractor and a service provider.",
            schema=ServiceContractData,
            example={
                "contractor_name": "Acme Indústria S.A.",
                "contractor_document": "12.345.678/0001-99",
                "contractor_address": "Av. Paulista, 1000, São Paulo - SP",
                "provider_name": "Tech Soluções Ltda",
                "provider_document": "11.222.333/0001-44",
                "provider_address": "Rua das Flores, 50, Campinas - SP",
                "services": "Suporte técnico de TI, manutenção de computadores e rede, "
                "com atendimento remoto em horário comercial.",
                "start_date": "2027-01-01",
                "end_date": "2027-12-31",
                "value": 4500.0,
                "payment_terms": "Pagamento mensal até o dia 10 de cada mês, via boleto.",
                "termination_notice_days": 30,
                "jurisdiction_city": "São Paulo",
                "city": "São Paulo",
                "signing_date": "2026-12-15",
            },
        ),
        TemplateDefinition(
            name="quotation",
            filename="quotation.docx",
            category="sales",
            description="Commercial quotation with items, discount and conditions.",
            schema=QuotationData,
            example={
                "company_name": "Tech Soluções Ltda",
                "company_tax_id": "11.222.333/0001-44",
                "company_contact": "vendas@techsolucoes.com.br · (11) 4000-1234",
                "client_name": "Acme Indústria S.A.",
                "client_contact": "compras@acme.com.br",
                "quote_number": "ORC-2026-087",
                "issue_date": "2026-12-02",
                "valid_until": "2026-12-17",
                "items": [
                    {"description": 'Notebook 14" i7 16GB', "quantity": 5, "unit_price": 5200},
                    {"description": 'Monitor 27" 4K', "quantity": 5, "unit_price": 1900},
                    {"description": "Instalação e configuração", "quantity": 1, "unit_price": 800},
                ],
                "discount_percent": 5,
                "payment_terms": "30/60 dias via boleto",
                "delivery_time": "10 dias úteis",
                "notes": "Garantia de 12 meses on-site.",
            },
        ),
        TemplateDefinition(
            name="payment_reminder",
            filename="payment_reminder.docx",
            category="finance",
            description="Notice to a debtor about an overdue payment, with late fee.",
            schema=PaymentReminderData,
            example={
                "creditor_name": "Tech Soluções Ltda",
                "creditor_tax_id": "11.222.333/0001-44",
                "creditor_contact": "financeiro@techsolucoes.com.br",
                "debtor_name": "Comercial Lima ME",
                "debtor_document": "55.666.777/0001-88",
                "invoice_number": "1187",
                "original_due_date": "2026-11-10",
                "amount": 3200.0,
                "late_fee_percent": 2,
                "payment_instructions": "PIX: financeiro@techsolucoes.com.br\n"
                "Banco 001 · Agência 1234 · Conta 56789-0",
                "new_due_date": "2026-12-10",
                "city": "Campinas",
                "issue_date": "2026-12-02",
            },
        ),
        TemplateDefinition(
            name="meeting_minutes",
            filename="meeting_minutes.docx",
            category="admin",
            description="Minutes of a meeting: participants, agenda, decisions and action items.",
            schema=MeetingMinutesData,
            example={
                "organization": "Acme Indústria S.A.",
                "title": "Planejamento de compras 2027",
                "meeting_date": "2026-12-02",
                "start_time": "14:00",
                "end_time": "15:30",
                "location": "Sala 3 / Google Meet",
                "facilitator": "Ana Costa",
                "participants": ["Ana Costa", "Carlos Souza", "Maria Silva"],
                "agenda": ["Revisão de fornecedores", "Orçamento do 1º trimestre"],
                "discussion": "Foram comparadas as propostas de três fornecedores de TI.",
                "decisions": ["Aprovar a proposta da Tech Soluções com 5% de desconto"],
                "action_items": [
                    {
                        "task": "Enviar pedido de compra",
                        "owner": "Maria Silva",
                        "due_date": "2026-12-05",
                    },
                    {
                        "task": "Atualizar orçamento",
                        "owner": "Carlos Souza",
                        "due_date": "2026-12-10",
                    },
                ],
            },
        ),
    )
}
