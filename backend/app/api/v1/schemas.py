from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel


class KpiSummary(BaseModel):
    repositories_tracked: int
    models_indexed: int
    community_threads: int
    active_providers: int


class ProviderTrendPoint(BaseModel):
    provider_slug: str
    provider_name: str
    metric_count: int
    total_value: float


class MetricItemOut(BaseModel):
    provider_slug: str
    organisation_id: str
    team_id: Optional[str]
    metric_category: str
    metric_name: str
    entity_key: str
    entity_name: str
    metric_value: float
    unit: str
    dimensions: dict[str, Any]
    is_demo_seed: bool
    recorded_at: datetime


class ProviderStatusOut(BaseModel):
    slug: str
    display_name: str
    status: str
    last_refresh_at: datetime
    records_tracked: int
    description: str


class OverviewResponse(BaseModel):
    data_notice: str
    last_refresh_at: Optional[datetime]
    kpis: KpiSummary
    provider_breakdown: list[ProviderTrendPoint]
    metrics: list[MetricItemOut]
    providers: list[ProviderStatusOut]
