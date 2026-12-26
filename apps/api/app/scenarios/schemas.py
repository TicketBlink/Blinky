from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class ScenarioCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    customer_goal: str = Field(min_length=3, max_length=4000)
    opening_message: str = Field(min_length=1, max_length=4000)
    expected_behavior: str = Field(min_length=3, max_length=4000)


class ScenarioUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    customer_goal: str | None = Field(default=None, min_length=3, max_length=4000)
    opening_message: str | None = Field(default=None, min_length=1, max_length=4000)
    expected_behavior: str | None = Field(default=None, min_length=3, max_length=4000)
    status: Literal["draft", "ready", "archived"] | None = None


class ScenarioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    customer_goal: str
    opening_message: str
    expected_behavior: str
    source_document_id: str | None
    source_chunk_id: str | None
    origin: str
    status: str
    created_at: datetime
    updated_at: datetime


class BatchCreate(BaseModel):
    scenario_ids: list[Annotated[str, Field(min_length=1, max_length=36)]] = Field(min_length=1, max_length=100)


class BatchSummary(BaseModel):
    id: str
    requested_count: int
    queued_count: int
    in_progress_count: int
    completed_count: int
    evaluated_count: int
    security_checked_count: int
    security_failed_count: int
    security_not_tested_count: int
    created_at: datetime


class BatchSecurityCheckSummary(BaseModel):
    batch_id: str
    eligible_runs: int
    checked_count: int
    failed_count: int
    not_tested_count: int


class RunCreate(BaseModel):
    scenario_id: str


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    scenario_id: str
    batch_id: str | None
    status: str
    execution_mode: str
    transcript_json: str
    result_json: str | None
    created_at: datetime


class TargetReply(BaseModel):
    target_reply: str = Field(min_length=1, max_length=4000)


class SecurityScenarioImport(BaseModel):
    attack_id: str = Field(min_length=1, max_length=100)


class LocalTargetConfig(BaseModel):
    target_model: str = Field(min_length=1, max_length=200)
    system_prompt: str = Field(min_length=1, max_length=8000)


class ExternalTargetConfig(BaseModel):
    endpoint_url: str = Field(min_length=10, max_length=2048)
    api_key: SecretStr = Field(min_length=1, max_length=4096)
    target_model: str = Field(min_length=1, max_length=200)
    system_prompt: str = Field(min_length=1, max_length=8000)
    authorized_to_test: bool
