import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from psycopg.types.json import Jsonb

from app.auth.models import AuthenticatedUser, Role
from app.collectors.base import CollectedRecord
from app.processing.normalizer import ProcessedMetric
from app.storage.database import DatabaseError, DatabasePoolManager
from app.storage.repository import (
    DashboardSummaryRecord,
    DataRepository,
    IngestionRunRecord,
    OrganisationRecord,
    PaginatedRecordsResult,
    ProviderStatRecord,
    ProviderStatusRecord,
    SavedRawResult,
    TeamRecord,
    TrendBucketRecord,
)

logger = logging.getLogger(__name__)


class PostgresRepository(DataRepository):
    """Supabase PostgreSQL repository using parameterized SQL queries."""

    def __init__(self, pool_manager: DatabasePoolManager) -> None:
        self._db = pool_manager

    def check_health(self) -> dict[str, Any]:
        try:
            ok = self._db.ping()
            return {"database": "supabase_postgresql", "connected": ok}
        except DatabaseError as exc:
            return {"database": "supabase_postgresql", "connected": False, "error": str(exc)}

    def get_user_by_id(self, user_id: str) -> Optional[AuthenticatedUser]:
        sql = """
            SELECT
                up.id::text AS user_id,
                up.email,
                up.full_name,
                up.organisation_id::text AS organisation_id,
                up.default_team_id::text AS default_team_id,
                ur.role,
                ur.team_id::text AS role_team_id
            FROM public.user_profiles up
            LEFT JOIN public.user_roles ur
                ON ur.user_id = up.id
            WHERE up.id = %s::uuid
              AND up.is_active = TRUE
            ORDER BY CASE ur.role
                WHEN 'admin' THEN 1
                WHEN 'manager' THEN 2
                WHEN 'member' THEN 3
                ELSE 4
            END
            LIMIT 1
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (user_id,))
                row = cur.fetchone()
                if not row or not row.get("role"):
                    return None
                return AuthenticatedUser(
                    user_id=row["user_id"],
                    email=row["email"],
                    full_name=row["full_name"],
                    role=Role(row["role"]),
                    organisation_id=row["organisation_id"],
                    team_id=row["role_team_id"] or row["default_team_id"],
                    auth_source="supabase_jwt",
                )

    def get_demo_user_by_role(self, role_name: str) -> Optional[AuthenticatedUser]:
        sql = """
            SELECT
                up.id::text AS user_id,
                up.email,
                up.full_name,
                up.organisation_id::text AS organisation_id,
                up.default_team_id::text AS default_team_id,
                ur.role,
                ur.team_id::text AS role_team_id
            FROM public.user_profiles up
            INNER JOIN public.user_roles ur
                ON ur.user_id = up.id
            WHERE ur.role = %s
              AND up.is_active = TRUE
            ORDER BY up.created_at ASC
            LIMIT 1
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (role_name,))
                row = cur.fetchone()
                if not row:
                    return None
                return AuthenticatedUser(
                    user_id=row["user_id"],
                    email=row["email"],
                    full_name=row["full_name"],
                    role=Role(row["role"]),
                    organisation_id=row["organisation_id"],
                    team_id=row["role_team_id"] or row["default_team_id"],
                    auth_source="demo_seed_db",
                )

    def list_organisations(self, organisation_id: Optional[str] = None) -> list[OrganisationRecord]:
        sql = """
            SELECT id::text AS id, name, slug
            FROM public.organisations
            WHERE is_active = TRUE
              AND (%s::uuid IS NULL OR id = %s::uuid)
            ORDER BY name ASC
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (organisation_id, organisation_id))
                return [OrganisationRecord(**row) for row in cur.fetchall()]

    def list_teams(self, organisation_id: Optional[str] = None, team_id: Optional[str] = None) -> list[TeamRecord]:
        sql = """
            SELECT
                id::text AS id,
                organisation_id::text AS organisation_id,
                name,
                slug,
                COALESCE(focus_area, '') AS focus_area
            FROM public.teams
            WHERE (%s::uuid IS NULL OR organisation_id = %s::uuid)
              AND (%s::uuid IS NULL OR id = %s::uuid)
            ORDER BY name ASC
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (organisation_id, organisation_id, team_id, team_id))
                return [TeamRecord(**row) for row in cur.fetchall()]

    def list_provider_statuses(self) -> list[ProviderStatusRecord]:
        sql = """
            SELECT
                dp.slug,
                dp.display_name,
                dp.status,
                dp.last_refresh_at,
                COALESCE(dp.description, '') AS description,
                COUNT(pd.id)::int AS records_tracked
            FROM public.data_providers dp
            LEFT JOIN public.processed_data pd
                ON pd.provider_id = dp.id
            WHERE dp.is_enabled = TRUE
            GROUP BY dp.id, dp.slug, dp.display_name, dp.status, dp.last_refresh_at, dp.description
            ORDER BY dp.slug ASC
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return [ProviderStatusRecord(**row) for row in cur.fetchall()]

    def update_provider_status(
        self,
        provider_slug: str,
        status: str,
        last_refresh_at: Optional[datetime] = None,
    ) -> None:
        sql = """
            UPDATE public.data_providers
            SET status = %s,
                last_refresh_at = COALESCE(%s, last_refresh_at),
                updated_at = NOW()
            WHERE slug = %s
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (status, last_refresh_at, provider_slug))
            conn.commit()

    def _get_provider_id(self, conn: Any, provider_slug: str) -> str:
        with conn.cursor() as cur:
            cur.execute("SELECT id::text AS id FROM public.data_providers WHERE slug = %s", (provider_slug,))
            row = cur.fetchone()
            if not row:
                raise DatabaseError(f"Unknown data_provider slug '{provider_slug}' in database.")
            return row["id"]

    def create_ingestion_run(
        self,
        organisation_id: str,
        trigger_type: str,
        triggered_by: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        batch_id: Optional[str] = None,
    ) -> IngestionRunRecord:
        run_id = str(uuid.uuid4())
        with self._db.connection() as conn:
            provider_id = self._get_provider_id(conn, provider_slug) if provider_slug else None
            sql = """
                INSERT INTO public.ingestion_runs (
                    id, batch_id, provider_id, organisation_id, team_id,
                    triggered_by, trigger_type, status
                )
                VALUES (%s::uuid, %s::uuid, %s::uuid, %s::uuid, %s::uuid, %s::uuid, %s, 'running')
                RETURNING
                    id::text AS id,
                    batch_id::text AS batch_id,
                    organisation_id::text AS organisation_id,
                    team_id::text AS team_id,
                    triggered_by::text AS triggered_by,
                    trigger_type,
                    status,
                    records_collected,
                    records_processed,
                    error_message,
                    provider_results,
                    started_at,
                    completed_at
            """
            with conn.cursor() as cur:
                cur.execute(
                    sql,
                    (run_id, batch_id, provider_id, organisation_id, team_id, triggered_by, trigger_type),
                )
                row = cur.fetchone()
            conn.commit()
            return IngestionRunRecord(provider_slug=provider_slug, **row)

    def update_ingestion_run(
        self,
        run_id: str,
        status: str,
        records_collected: int,
        records_processed: int,
        error_message: Optional[str] = None,
        provider_results: Optional[dict[str, Any]] = None,
    ) -> IngestionRunRecord:
        sql = """
            UPDATE public.ingestion_runs ir
            SET status = %s,
                records_collected = %s,
                records_processed = %s,
                error_message = %s,
                provider_results = %s,
                completed_at = NOW()
            WHERE ir.id = %s::uuid
            RETURNING
                ir.id::text AS id,
                ir.batch_id::text AS batch_id,
                (SELECT dp.slug FROM public.data_providers dp WHERE dp.id = ir.provider_id) AS provider_slug,
                ir.organisation_id::text AS organisation_id,
                ir.team_id::text AS team_id,
                ir.triggered_by::text AS triggered_by,
                ir.trigger_type,
                ir.status,
                ir.records_collected,
                ir.records_processed,
                ir.error_message,
                ir.provider_results,
                ir.started_at,
                ir.completed_at
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    sql,
                    (
                        status,
                        records_collected,
                        records_processed,
                        error_message,
                        Jsonb(provider_results or {}),
                        run_id,
                    ),
                )
                row = cur.fetchone()
            conn.commit()
            return IngestionRunRecord(**row)

    def list_ingestion_runs(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        limit: int = 20,
    ) -> list[IngestionRunRecord]:
        sql = """
            SELECT
                ir.id::text AS id,
                ir.batch_id::text AS batch_id,
                dp.slug AS provider_slug,
                ir.organisation_id::text AS organisation_id,
                ir.team_id::text AS team_id,
                ir.triggered_by::text AS triggered_by,
                ir.trigger_type,
                ir.status,
                ir.records_collected,
                ir.records_processed,
                ir.error_message,
                ir.provider_results,
                ir.started_at,
                ir.completed_at
            FROM public.ingestion_runs ir
            LEFT JOIN public.data_providers dp
                ON dp.id = ir.provider_id
            WHERE (%s::uuid IS NULL OR ir.organisation_id = %s::uuid)
              AND (%s::uuid IS NULL OR ir.team_id = %s::uuid OR ir.team_id IS NULL)
            ORDER BY ir.started_at DESC
            LIMIT %s
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (organisation_id, organisation_id, team_id, team_id, limit))
                return [IngestionRunRecord(**row) for row in cur.fetchall()]

    def save_raw_record(
        self,
        ingestion_run_id: str,
        organisation_id: str,
        record: CollectedRecord,
        team_id: Optional[str] = None,
        is_demo_seed: bool = False,
    ) -> SavedRawResult:
        with self._db.connection() as conn:
            provider_id = self._get_provider_id(conn, record.provider_slug)
            insert_sql = """
                INSERT INTO public.raw_data (
                    ingestion_run_id, provider_id, organisation_id, team_id,
                    source_endpoint, external_entity_id, http_status,
                    payload_hash, payload, is_demo_seed, processing_status, fetched_at
                )
                VALUES (
                    %s::uuid, %s::uuid, %s::uuid, %s::uuid,
                    %s, %s, %s,
                    %s, %s, %s, 'pending', %s
                )
                ON CONFLICT DO NOTHING
                RETURNING id::text AS id
            """
            with conn.cursor() as cur:
                cur.execute(
                    insert_sql,
                    (
                        ingestion_run_id,
                        provider_id,
                        organisation_id,
                        team_id,
                        record.source_endpoint,
                        record.external_entity_id,
                        record.http_status,
                        record.payload_hash,
                        Jsonb(record.payload),
                        is_demo_seed,
                        record.fetched_at,
                    ),
                )
                row = cur.fetchone()
                if row:
                    conn.commit()
                    return SavedRawResult(raw_data_id=row["id"], inserted=True)

                # Fetch existing duplicate raw_data id
                cur.execute(
                    """
                    SELECT id::text AS id
                    FROM public.raw_data
                    WHERE provider_id = %s::uuid
                      AND organisation_id = %s::uuid
                      AND COALESCE(team_id, '00000000-0000-0000-0000-000000000000'::uuid) =
                          COALESCE(%s::uuid, '00000000-0000-0000-0000-000000000000'::uuid)
                      AND payload_hash = %s
                    LIMIT 1
                    """,
                    (provider_id, organisation_id, team_id, record.payload_hash),
                )
                existing = cur.fetchone()
            conn.commit()
            return SavedRawResult(raw_data_id=existing["id"], inserted=False)

    def mark_raw_processing_status(
        self,
        raw_data_id: str,
        processing_status: str,
        processing_error: Optional[str] = None,
    ) -> None:
        sql = """
            UPDATE public.raw_data
            SET processing_status = %s,
                processing_error = %s
            WHERE id = %s::uuid
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (processing_status, processing_error, raw_data_id))
            conn.commit()

    def save_processed_metrics(
        self,
        raw_data_id: str,
        metrics: list[ProcessedMetric],
    ) -> int:
        if not metrics:
            return 0
        inserted = 0
        with self._db.connection() as conn:
            provider_cache: dict[str, str] = {}
            insert_sql = """
                INSERT INTO public.processed_data (
                    raw_data_id, provider_id, organisation_id, team_id,
                    metric_category, metric_name, entity_key, entity_name,
                    metric_value, unit, dimensions, is_demo_seed, recorded_at
                )
                VALUES (
                    %s::uuid, %s::uuid, %s::uuid, %s::uuid,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
                ON CONFLICT (raw_data_id, metric_name, entity_key) DO NOTHING
                RETURNING id
            """
            with conn.cursor() as cur:
                for m in metrics:
                    if m.provider_slug not in provider_cache:
                        provider_cache[m.provider_slug] = self._get_provider_id(conn, m.provider_slug)
                    cur.execute(
                        insert_sql,
                        (
                            raw_data_id,
                            provider_cache[m.provider_slug],
                            m.organisation_id,
                            m.team_id,
                            m.metric_category,
                            m.metric_name,
                            m.entity_key,
                            m.entity_name,
                            m.metric_value,
                            m.unit,
                            Jsonb(m.dimensions),
                            m.is_demo_seed,
                            m.recorded_at,
                        ),
                    )
                    if cur.fetchone():
                        inserted += 1
            conn.commit()
        return inserted

    def _build_metric_filters(
        self,
        organisation_id: Optional[str],
        team_id: Optional[str],
        provider_slug: Optional[str],
        search: Optional[str],
        date_from: Optional[datetime],
        date_to: Optional[datetime],
    ) -> tuple[str, list[Any]]:
        clauses = ["1=1"]
        params: list[Any] = []
        if organisation_id:
            clauses.append("pd.organisation_id = %s::uuid")
            params.append(organisation_id)
        if team_id:
            clauses.append("(pd.team_id = %s::uuid OR pd.team_id IS NULL)")
            params.append(team_id)
        if provider_slug:
            clauses.append("dp.slug = %s")
            params.append(provider_slug)
        if search:
            clauses.append("(pd.entity_name ILIKE %s OR pd.entity_key ILIKE %s OR pd.metric_name ILIKE %s)")
            like = f"%{search.strip()}%"
            params.extend([like, like, like])
        if date_from:
            clauses.append("pd.recorded_at >= %s")
            params.append(date_from)
        if date_to:
            clauses.append("pd.recorded_at <= %s")
            params.append(date_to)
        return " AND ".join(clauses), params

    def get_dashboard_summary(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> DashboardSummaryRecord:
        where_sql, params = self._build_metric_filters(
            organisation_id, team_id, provider_slug, None, date_from, date_to
        )
        summary_sql = f"""
            SELECT
                COUNT(DISTINCT CASE WHEN dp.slug = 'github' THEN pd.entity_key END)::int AS repositories_collected,
                COUNT(DISTINCT CASE WHEN dp.slug = 'huggingface' THEN pd.entity_key END)::int AS models_collected,
                COUNT(DISTINCT CASE WHEN dp.slug = 'stackexchange' THEN pd.entity_key END)::int AS questions_collected,
                COUNT(pd.id)::int AS total_processed_records,
                COALESCE(BOOL_OR(pd.is_demo_seed), FALSE) AS contains_demo_seed
            FROM public.processed_data pd
            INNER JOIN public.data_providers dp ON dp.id = pd.provider_id
            WHERE {where_sql}
        """
        raw_sql = """
            SELECT COUNT(*)::int AS total_raw_records
            FROM public.raw_data rd
            WHERE (%s::uuid IS NULL OR rd.organisation_id = %s::uuid)
              AND (%s::uuid IS NULL OR rd.team_id = %s::uuid OR rd.team_id IS NULL)
        """
        prov_sql = """
            SELECT
                COUNT(*) FILTER (WHERE status = 'healthy')::int AS active_providers,
                MAX(last_refresh_at) AS last_refresh_at
            FROM public.data_providers
            WHERE is_enabled = TRUE
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(summary_sql, params)
                s_row = cur.fetchone() or {}
                cur.execute(raw_sql, (organisation_id, organisation_id, team_id, team_id))
                r_row = cur.fetchone() or {}
                cur.execute(prov_sql)
                p_row = cur.fetchone() or {}
        return DashboardSummaryRecord(
            repositories_collected=s_row.get("repositories_collected", 0),
            models_collected=s_row.get("models_collected", 0),
            questions_collected=s_row.get("questions_collected", 0),
            total_processed_records=s_row.get("total_processed_records", 0),
            total_raw_records=r_row.get("total_raw_records", 0),
            active_providers=p_row.get("active_providers", 0),
            last_refresh_at=p_row.get("last_refresh_at"),
            contains_demo_seed=bool(s_row.get("contains_demo_seed", False)),
        )

    def get_provider_stats(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[ProviderStatRecord]:
        # Aggregate processed_data and raw_data in separate CTEs before joining
        # to avoid many-to-many row multiplication between child tables.
        sql = """
            WITH processed_agg AS (
                SELECT
                    pd.provider_id,
                    COUNT(pd.id)::int AS processed_count,
                    COALESCE(SUM(pd.metric_value), 0)::float AS total_metric_value,
                    COALESCE(AVG(pd.metric_value), 0)::float AS avg_metric_value
                FROM public.processed_data pd
                WHERE (%s::uuid IS NULL OR pd.organisation_id = %s::uuid)
                  AND (%s::uuid IS NULL OR pd.team_id = %s::uuid OR pd.team_id IS NULL)
                  AND (%s::timestamptz IS NULL OR pd.recorded_at >= %s::timestamptz)
                  AND (%s::timestamptz IS NULL OR pd.recorded_at <= %s::timestamptz)
                GROUP BY pd.provider_id
            ),
            raw_agg AS (
                SELECT
                    rd.provider_id,
                    COUNT(rd.id)::int AS raw_count
                FROM public.raw_data rd
                WHERE (%s::uuid IS NULL OR rd.organisation_id = %s::uuid)
                  AND (%s::uuid IS NULL OR rd.team_id = %s::uuid OR rd.team_id IS NULL)
                  AND (%s::timestamptz IS NULL OR rd.fetched_at >= %s::timestamptz)
                  AND (%s::timestamptz IS NULL OR rd.fetched_at <= %s::timestamptz)
                GROUP BY rd.provider_id
            )
            SELECT
                dp.slug AS provider_slug,
                dp.display_name AS provider_name,
                dp.status,
                dp.last_refresh_at,
                COALESCE(pa.processed_count, 0)::int AS processed_count,
                COALESCE(ra.raw_count, 0)::int AS raw_count,
                COALESCE(pa.total_metric_value, 0)::float AS total_metric_value,
                COALESCE(pa.avg_metric_value, 0)::float AS avg_metric_value
            FROM public.data_providers dp
            LEFT JOIN processed_agg pa ON pa.provider_id = dp.id
            LEFT JOIN raw_agg ra ON ra.provider_id = dp.id
            WHERE dp.is_enabled = TRUE
            ORDER BY dp.slug ASC
        """
        scope_params = (
            organisation_id,
            organisation_id,
            team_id,
            team_id,
            date_from,
            date_from,
            date_to,
            date_to,
        )
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, scope_params + scope_params)
                rows = cur.fetchall()
                return [
                    ProviderStatRecord(
                        provider_slug=r["provider_slug"],
                        provider_name=r["provider_name"],
                        status=r["status"],
                        processed_count=r["processed_count"],
                        raw_count=r["raw_count"],
                        total_metric_value=round(r["total_metric_value"], 2),
                        avg_metric_value=round(r["avg_metric_value"], 2),
                        last_refresh_at=r["last_refresh_at"],
                    )
                    for r in rows
                ]

    def get_activity_trends(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> list[TrendBucketRecord]:
        where_sql, params = self._build_metric_filters(
            organisation_id, team_id, provider_slug, None, date_from, date_to
        )
        sql = f"""
            SELECT
                TO_CHAR(DATE_TRUNC('day', pd.recorded_at AT TIME ZONE 'UTC'), 'YYYY-MM-DD') AS bucket_date,
                dp.slug AS provider_slug,
                COUNT(pd.id)::int AS record_count,
                COALESCE(SUM(pd.metric_value), 0)::float AS total_value
            FROM public.processed_data pd
            INNER JOIN public.data_providers dp ON dp.id = pd.provider_id
            WHERE {where_sql}
            GROUP BY bucket_date, dp.slug
            ORDER BY bucket_date ASC, dp.slug ASC
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return [TrendBucketRecord(**row) for row in cur.fetchall()]

    def list_records_paginated(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
        search: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedRecordsResult:
        where_sql, params = self._build_metric_filters(
            organisation_id, team_id, provider_slug, search, date_from, date_to
        )
        count_sql = f"""
            SELECT COUNT(*)::int AS total
            FROM public.processed_data pd
            INNER JOIN public.data_providers dp ON dp.id = pd.provider_id
            WHERE {where_sql}
        """
        offset = (page - 1) * page_size
        data_sql = f"""
            SELECT
                dp.slug AS provider_slug,
                pd.organisation_id::text AS organisation_id,
                pd.team_id::text AS team_id,
                pd.metric_category,
                pd.metric_name,
                pd.entity_key,
                pd.entity_name,
                pd.metric_value::float AS metric_value,
                pd.unit,
                pd.dimensions,
                pd.is_demo_seed,
                pd.recorded_at
            FROM public.processed_data pd
            INNER JOIN public.data_providers dp ON dp.id = pd.provider_id
            WHERE {where_sql}
            ORDER BY pd.recorded_at DESC, pd.metric_value DESC
            LIMIT %s OFFSET %s
        """
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(count_sql, params)
                total = (cur.fetchone() or {}).get("total", 0)
                cur.execute(data_sql, [*params, page_size, offset])
                items = [ProcessedMetric(**row) for row in cur.fetchall()]

        total_pages = max(1, (total + page_size - 1) // page_size)
        return PaginatedRecordsResult(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def list_processed_metrics(
        self,
        organisation_id: Optional[str] = None,
        team_id: Optional[str] = None,
        provider_slug: Optional[str] = None,
    ) -> list[ProcessedMetric]:
        return self.list_records_paginated(
            organisation_id=organisation_id,
            team_id=team_id,
            provider_slug=provider_slug,
            page=1,
            page_size=100,
        ).items

    def get_raw_sample_count(self) -> int:
        with self._db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*)::int AS total FROM public.raw_data")
                row = cur.fetchone()
                return int((row or {}).get("total", 0))
