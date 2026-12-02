"""Structured data schemas per document type. The LLM must return data matching these models."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DocumentType = Literal["invoice", "receipt", "contract", "id_document", "other"]


class DocumentClassification(BaseModel):
    document_type: DocumentType
    confidence: float = Field(ge=0, le=1)


class LineItem(BaseModel):
    description: str
    quantity: float | None
    unit_price: float | None
    total: float | None


class InvoiceData(BaseModel):
    supplier: str | None
    tax_id: str | None = Field(description="Supplier tax id (e.g. CNPJ), digits only")
    customer: str | None
    invoice_number: str | None
    issue_date: str | None = Field(description="ISO 8601 date (YYYY-MM-DD)")
    due_date: str | None = Field(description="ISO 8601 date (YYYY-MM-DD)")
    currency: str | None = Field(description="ISO 4217 code, e.g. BRL")
    total_amount: float | None
    items: list[LineItem]


class ReceiptData(BaseModel):
    merchant: str | None
    tax_id: str | None
    date: str | None = Field(description="ISO 8601 date (YYYY-MM-DD)")
    payment_method: str | None
    currency: str | None
    total_amount: float | None


class ContractData(BaseModel):
    title: str | None
    parties: list[str]
    start_date: str | None = Field(description="ISO 8601 date (YYYY-MM-DD)")
    end_date: str | None = Field(description="ISO 8601 date (YYYY-MM-DD)")
    value: float | None
    currency: str | None
    summary: str | None


class IdDocumentData(BaseModel):
    full_name: str | None
    document_number: str | None
    birth_date: str | None = Field(description="ISO 8601 date (YYYY-MM-DD)")
    issue_date: str | None
    issuer: str | None


class KeyValue(BaseModel):
    key: str
    value: str


class GenericDocumentData(BaseModel):
    title: str | None
    summary: str | None
    # A list rather than a dict: OpenAI strict structured outputs reject free-form objects.
    entries: list[KeyValue]


SCHEMAS_BY_TYPE: dict[str, type[BaseModel]] = {
    "invoice": InvoiceData,
    "receipt": ReceiptData,
    "contract": ContractData,
    "id_document": IdDocumentData,
    "other": GenericDocumentData,
}


class ExtractionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID
    document_type: str
    data: dict
    used_ocr: bool
    corrected_by_user: bool
    updated_at: datetime


class ExtractionUpdate(BaseModel):
    data: dict
