"""Compose family timings: where one compose job spends its time, one row per family.

The worker records one aggregated `compose.<family>` span per family per compose job
(`app.compose_families` owns the vocabulary) beside the job's `compose` span. This report
joins the family rows to that job's `compose` span over the newest N compose jobs (a
compose job is a `spans` row with stage `compose`) and states n, median ms, p95 ms and
each family's share of the window's compose median, worst first.

One compose job is one `job_id`: a reaped job keeps its id and can run again, so a crashed
worker that already flushed spans leaves two `compose` rows for it. The window keeps the
latest such row per `job_id`, so its family rows join once and the median counts the job
once.

Families are nested phases of one compose, not a partition: the critic runs inside the
walk phases, so shares can add past 100 %. A family with no row in the window (an older
job, or a paper with no desks) is absent, never a measured zero.
"""

from __future__ import annotations

from ._spec import ReportSpec

__all__ = ["REPORTS_FAMILIES"]

REPORTS_FAMILIES: dict[str, ReportSpec] = {
    "compose-families": ReportSpec(
        "Compose families (share of compose median)",
        "Per family stage over the last N compose jobs: n, median ms, p95 ms and share % of "
        "the window's compose median, worst first; nested phases, not a partition.",
        """
        WITH compose_spans AS (
            SELECT job_id, duration_ms AS compose_ms, ended_unix_ms,
                   row_number() OVER (
                       PARTITION BY job_id ORDER BY ended_unix_ms DESC, duration_ms DESC
                   ) AS attempt
            FROM spans WHERE stage = 'compose'),
        compose_jobs AS (
            SELECT job_id, compose_ms,
                   row_number() OVER (ORDER BY ended_unix_ms DESC, job_id DESC) AS seq
            FROM compose_spans WHERE attempt = 1),
        window_jobs AS (
            SELECT job_id, compose_ms FROM compose_jobs WHERE seq <= $runs_window),
        window_median AS (
            SELECT median(compose_ms) AS median_ms FROM window_jobs),
        family_rows AS (
            SELECT s.stage, s.duration_ms
            FROM spans s JOIN window_jobs w USING (job_id)
            WHERE s.stage LIKE 'compose.%'),
        stats AS (
            SELECT stage, count(*) AS n,
                   median(duration_ms) AS median_ms,
                   quantile_cont(duration_ms, 0.95) AS p95_ms
            FROM family_rows GROUP BY stage)
        SELECT st.stage, st.n,
               round(st.median_ms, 1) AS median_ms,
               round(st.p95_ms, 1) AS p95_ms,
               round(100.0 * st.median_ms / nullif(m.median_ms, 0), 1) AS share_pct
        FROM stats st CROSS JOIN window_median m
        ORDER BY st.median_ms DESC, st.stage LIMIT $limit
        """,
        ("stage", "n", "median_ms", "p95_ms", "share_pct"),
    ),
}
