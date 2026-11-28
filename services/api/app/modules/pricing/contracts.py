from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field

class ApprovalRequest(BaseModel):
    recommendation_id: UUID
    store_id: UUID
    inventory_id: UUID
    expected_inventory_version: int = Field(ge=1)
    current_price_paise: int = Field(gt=0)
    proposed_price_paise: int = Field(gt=0)
    created_at_utc: datetime
    decision: Literal['pending'] = 'pending'

class ApprovalDecision(BaseModel):
    recommendation_id: UUID
    expected_inventory_version: int = Field(ge=1)
    decision: Literal['approve','reject']
    reason: str = Field(default='',max_length=500)
