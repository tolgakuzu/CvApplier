"""Structured inputs and model responses from the desktop application."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class JobPosting(BaseModel):
    source: str
    market: Literal["turkey", "global_remote", "germany"]
    title: str
    company: str
    location: str = ""
    url: str
    apply_url: str = ""  # employer/ATS apply link when discoverable
    description: str = ""


class Evaluation(BaseModel):
    """Structured output schema for the evaluation LLM call."""

    match_score: int = Field(
        description="Integer match score from 1 (no fit) to 10 (perfect fit)"
    )
    posting_language: Literal["tr", "en", "de", "other"] = Field(
        description="Primary language of the job posting text"
    )

    language_requirement: Literal["english_ok", "german_required", "unclear"] = Field(
        default="unclear",
        description="Whether English suffices for this role, German is required, "
        "or the posting leaves it ambiguous",
    )
    matching_strengths: list[str] = Field(
        description="Concrete requirements from the posting that the CV demonstrably satisfies"
    )
    gaps: list[str] = Field(
        description="Concrete requirements from the posting that the CV does not satisfy"
    )
    verdict: str = Field(description="One-sentence hiring-manager style verdict")


class DirectEvaluation(Evaluation):
    """Extra evidence for Germany, produced in the same Claude call as the score."""

    class Evidence(BaseModel):
        requirement: str = Field(
            description="Exact short quote from the job description"
        )
        cv_fact: str = Field(
            description="Exact short quote from a skill, education or CV experience"
        )

    evidence: list[Evidence]
    all_mandatory_met: bool
    work_mode: Literal["fully_remote_germany", "on_site_or_hybrid", "unclear"]
    application_method: Literal["email", "portal", "unclear"]
    email_instruction: str = Field(
        description="Exact quote including application address, or empty"
    )
    documents: Literal["cv_only", "cv_and_letter", "cv_and_note", "other_or_unclear"]
    blockers: list[str] = Field(
        description="Required answers, eligibility issues or missing material"
    )
