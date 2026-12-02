"""Registry of available document templates and the data each one requires."""

from dataclasses import dataclass

from pydantic import BaseModel, Field


class EmploymentDeclarationData(BaseModel):
    employee_name: str = Field(min_length=1)
    employee_document: str = Field(min_length=1, description="Employee id number (e.g. CPF)")
    position: str = Field(min_length=1)
    start_date: str = Field(description="ISO 8601 date (YYYY-MM-DD)")
    salary: float | None = None
    company_name: str = Field(min_length=1)
    company_tax_id: str = Field(min_length=1, description="Company tax id (e.g. CNPJ)")
    company_address: str | None = None
    city: str = Field(min_length=1)
    issue_date: str = Field(description="ISO 8601 date (YYYY-MM-DD)")


class ReportItem(BaseModel):
    description: str
    total: float | None = None


class FinancialReportData(BaseModel):
    company_name: str = Field(min_length=1)
    supplier: str = Field(min_length=1)
    tax_id: str | None = None
    invoice_number: str | None = None
    issue_date: str | None = None
    due_date: str | None = None
    currency: str = "BRL"
    total_amount: float
    items: list[ReportItem] = []
    notes: str | None = None
    prepared_on: str = Field(description="ISO 8601 date (YYYY-MM-DD)")


@dataclass(frozen=True)
class TemplateDefinition:
    name: str
    filename: str
    description: str
    schema: type[BaseModel]


TEMPLATES: dict[str, TemplateDefinition] = {
    template.name: template
    for template in (
        TemplateDefinition(
            name="employment_declaration",
            filename="employment_declaration.docx",
            description="Declaration confirming an employee's position and employment details.",
            schema=EmploymentDeclarationData,
        ),
        TemplateDefinition(
            name="financial_report",
            filename="financial_report.docx",
            description="Financial summary of an invoice: supplier, amounts, items and due dates.",
            schema=FinancialReportData,
        ),
    )
}
