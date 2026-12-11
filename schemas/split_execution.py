
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ManualSplitPreviewAllocation(BaseModel):
    rule_id: UUID
    destination_id: UUID
    destination_type: str
    destination_name: str
    allocation_type: str
    amount_kobo: int
    status: str
    reason: str | None = None


class ManualSplitPreviewResponse(BaseModel):
    available_amount_kobo: int
    total_allocated_kobo: int
    remaining_amount_kobo: int
    has_skipped_allocations: bool
    allocations: list[ManualSplitPreviewAllocation]


class ManualSplitExecuteRequest(BaseModel):
    idempotency_key: UUID


class SplitExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    execution_type: str
    status: str
    total_amount_kobo: int
    has_skipped_allocations: bool
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class SplitExecutionListResponse(BaseModel):
    executions: list[SplitExecutionResponse]
