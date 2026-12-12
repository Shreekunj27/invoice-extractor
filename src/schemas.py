from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str = Field(description="Name or description of the billed item/service.")
    quantity: Optional[float] = Field(default=None, description="Quantity purchased, if shown.")
    unit_price: Optional[float] = Field(default=None, description="Price per single unit, if shown.")
    amount: float = Field(description="Line item total printed on the invoice.")


class InvoiceData(BaseModel):
    vendor: Optional[str] = Field(default=None, description="Vendor or company name.")
    invoice_number: Optional[str] = Field(default=None, description="Invoice or receipt number. Return null if absent.")
    date: Optional[str] = Field(default=None, description="Invoice date normalized to YYYY-MM-DD if unambiguous.")
    line_items: List[LineItem] = Field(default_factory=list, description="All billed line items.")
    tax: Optional[float] = Field(default=None, description="Tax amount printed on the invoice. 0.0 if explicitly zero, null if absent.")
    total: Optional[float] = Field(default=None, description="Exact grand total printed on the invoice. Do NOT recalculate.")


class ValidationIssue(BaseModel):
    code: str
    severity: Literal["error", "warning"]
    message: str


class ValidationResult(BaseModel):
    is_valid: bool
    confidence: Literal["High", "Medium", "Low"]
    computed_subtotal: float
    computed_total: float
    extracted_total: Optional[float]
    issues: List[ValidationIssue] = Field(default_factory=list)