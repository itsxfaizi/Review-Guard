"""Public request and response types and fixed text measurements."""
from typing import Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_TEXT = 10_000
LIMITATION = "Model estimate based on evaluation on an English hotel-review corpus. Interpret it with uncertainty."

Label = Literal["truthful", "deceptive"]
Predictor = Callable[[str], tuple[Label, float]]
Loader = Callable[[], Predictor]
ErrorCode = Literal[
    "invalid_request", "body_too_large", "unsupported_media_type", "body_timeout",
    "rate_limited", "body_busy", "model_unavailable", "inference_busy", "inference_timeout",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class AnalyzeRequest(StrictModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT, description="Must contain a non-whitespace character.")

    @field_validator("text")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Text must contain a non-whitespace character")
        return value


class Measurements(StrictModel):
    characters: int = Field(ge=0)
    whitespace_delimited_tokens: int = Field(ge=0)
    exclamation_marks: int = Field(ge=0)


class Analysis(StrictModel):
    label: Label
    score: float = Field(description="Signed unbounded LinearSVC decision margin. Positive selects deceptive. Zero or negative selects truthful.")
    measurements: Measurements
    limitation: str


class Error(StrictModel):
    code: ErrorCode
    message: str


class Readiness(StrictModel):
    ready: Literal[True]


def measure(text: str) -> Measurements:
    return Measurements(
        characters=len(text),
        whitespace_delimited_tokens=len(text.split()),
        exclamation_marks=text.count("!"),
    )
