from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class TextAnalysisRequest(BaseModel):
    subject: str = Field(default="", max_length=500)
    message: str = Field(max_length=50000)
    source_type: Literal["general", "email", "sms", "whatsapp"] = "general"

    @field_validator("subject", "message")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("message")
    @classmethod
    def message_not_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("El mensaje no puede estar vacío.")
        return value


class ImageConfirmationRequest(BaseModel):
    analysis_id: str = Field(min_length=8, max_length=64)
    confirmed_text: str = Field(max_length=50000)
    subject: str = Field(default="", max_length=500)

    @field_validator("confirmed_text", "subject")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("confirmed_text")
    @classmethod
    def confirmed_text_not_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("Confirma una transcripción no vacía antes de analizar.")
        return value


class RiskIndicator(BaseModel):
    code: str
    title: str
    detail: str
    evidence: list[str]


class PredictionResult(BaseModel):
    label: Literal["possible_phishing", "no_phishing_indications"]
    predicted_class: Literal[0, 1]
    phishing_score: float = Field(ge=0, le=1)
    legitimate_score: float = Field(ge=0, le=1)
    threshold: float = 0.5
    score_notice: str


class AnalysisResponse(BaseModel):
    analysis_id: str
    status: Literal["completed"] = "completed"
    source_type: str
    input_type: Literal["text", "image"]
    model: dict[str, Any]
    ocr: dict[str, Any]
    structured_extraction: dict[str, Any] = {}
    multilayer: dict[str, Any] = {}
    warnings: list[str]
    processing_ms: float = Field(ge=0)
    original_text: str
    processed_input: str
    prediction: PredictionResult
    indicators: list[RiskIndicator]
    explanation: str
    recommendations: list[str]
    experimental_notice: str


class OcrResponse(BaseModel):
    analysis_id: str
    status: Literal["awaiting_confirmation"] = "awaiting_confirmation"
    original_filename: str
    extracted_text: str
    normalized_text: str = ""
    suggested_subject: str = ""
    document_type: str
    ocr: dict[str, Any]
    structured_data: dict[str, Any]
    warnings: list[str]
    privacy_notice: str
    processing_ms: float = Field(default=0, ge=0)
