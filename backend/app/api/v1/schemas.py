from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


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
    last_refresh_at: Optional[datetime] = None
    records_tracked: int
    description: str


class OverviewResponse(BaseModel):
    data_notice: str
    last_refresh_at: Optional[datetime]
    kpis: KpiSummary
    provider_breakdown: list[ProviderTrendPoint]
    metrics: list[MetricItemOut]
    providers: list[ProviderStatusOut]


class DashboardSummaryOut(BaseModel):
    repositories_collected: int
    models_collected: int
    questions_collected: int
    total_processed_records: int
    total_raw_records: int
    active_providers: int
    last_refresh_at: Optional[datetime] = None
    contains_demo_seed: bool
    data_notice: str


class ProviderStatOut(BaseModel):
    provider_slug: str
    provider_name: str
    status: str
    processed_count: int
    raw_count: int
    total_metric_value: float
    avg_metric_value: float
    last_refresh_at: Optional[datetime] = None


class TrendBucketOut(BaseModel):
    bucket_date: str
    provider_slug: str
    record_count: int
    total_value: float


class PaginatedRecordsOut(BaseModel):
    items: list[MetricItemOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class IngestionTriggerRequest(BaseModel):
    provider: Optional[str] = Field(default=None, pattern="^(github|huggingface|stackexchange)$")
    organisation_id: Optional[str] = None
    team_id: Optional[str] = None


class IngestionRunOut(BaseModel):
    id: str
    batch_id: Optional[str] = None
    provider_slug: Optional[str] = None
    organisation_id: str
    team_id: Optional[str] = None
    triggered_by: Optional[str] = None
    trigger_type: str
    status: str
    records_collected: int
    records_processed: int
    error_message: Optional[str] = None
    provider_results: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime
    completed_at: Optional[datetime] = None
