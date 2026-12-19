from typing import Any

from pydantic import BaseModel, Field


class CsvRowError(BaseModel):
    row_number: int = Field(..., ge=1, description="1-based data row index (excluding header).")
    field: str | None = None
    message: str


class CsvPreviewResponse(BaseModel):
    filename: str
    total_rows: int
    valid_rows: int
    duplicate_rows: int
    invalid_rows: int
    errors: list[CsvRowError] = Field(default_factory=list)
    preview: list[dict[str, Any]] = Field(default_factory=list)
    duplicate_keys: list[str] = Field(default_factory=list)


class CsvCommitResponse(BaseModel):
    filename: str
    total_rows: int
    imported_count: int
    skipped_duplicates: int
    skipped_invalid: int
    errors: list[CsvRowError] = Field(default_factory=list)
