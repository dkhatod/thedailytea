"""Run-health: killed runs and untrustworthy verdicts, one row per flagged run."""

from __future__ import annotations

from ._spec import ReportSpec

__all__ = ["REPORTS_HEALTH"]

REPORTS_HEALTH: dict[str, ReportSpec] = {
    "run-health": ReportSpec(
        "Run health",
        "Killed runs, plus untrustworthy/unknown verdicts, missing finished_at, or exit/failure "
        "disagreement; issues name killer/cap and killed_s is seconds lost.",
        """
        WITH run_kill AS (
            SELECT r.*,
                   (coalesce(r.killer, '') NOT IN ('', 'exit')
                    OR lower(coalesce(r.verdict, '')) = 'killed'
                    OR (coalesce(r.stage, '') = 'receipt'
                        AND r.exit_code IN (124, 137))) AS is_killed
            FROM runs r),
        labelled AS (
            SELECT k.*,
                   CASE
                     WHEN not k.is_killed THEN NULL
                     WHEN k.killer = 'cap' THEN 'killed: cap '
                       || coalesce(CAST(k.killer_cap_s AS VARCHAR), '?') || 's'
                     WHEN k.killer = 'memory' THEN 'killed: memory '
                       || coalesce(CAST(k.killer_cap_mb AS VARCHAR), '?') || ' MB cap'
                     WHEN coalesce(k.killer, '') LIKE 'signal:%'
                          AND k.killer_reason IS NOT NULL
                       THEN 'killed: ' || k.killer || ' (' || k.killer_reason || ')'
                     WHEN coalesce(k.killer, '') NOT IN ('', 'exit')
                       THEN 'killed: ' || k.killer
                     WHEN lower(coalesce(k.verdict, '')) = 'killed'
                       THEN 'killed: unreported'
                     WHEN coalesce(k.stage, '') = 'receipt' AND k.exit_code IN (124, 137)
                       THEN 'killed: exit ' || CAST(k.exit_code AS VARCHAR)
                     ELSE NULL END AS kill_issue,
                   CASE
                     WHEN not k.is_killed THEN NULL
                     ELSE coalesce(
                       k.killed_s,
                       CASE WHEN k.started_at IS NOT NULL AND k.finished_at IS NOT NULL
                            THEN date_diff('millisecond', k.started_at, k.finished_at)
                                 / 1000.0
                            ELSE NULL END)
                     END AS killed_s_value
            FROM run_kill k),
        flagged AS (
            SELECT run_id, 'verdict untrustworthy/unknown' AS issue FROM runs
            WHERE verdict IS NULL OR lower(verdict) = 'unknown'
               OR lower(verdict) LIKE '%untrust%'
            UNION ALL
            SELECT run_id, 'missing finished_at' FROM runs WHERE finished_at IS NULL
            UNION ALL
            SELECT run_id, 'exit 0 but failures recorded' FROM runs
            WHERE exit_code = 0 AND coalesce(failed, 0) > 0
            UNION ALL
            SELECT run_id, 'exit non-zero but no failures recorded' FROM runs
            WHERE exit_code IS NOT NULL AND exit_code <> 0
              AND coalesce(failed, 0) = 0 AND coalesce(passed, 0) > 0
            UNION ALL
            SELECT run_id, kill_issue FROM labelled WHERE kill_issue IS NOT NULL)
        SELECT l.run_id, l.started_at, coalesce(l.stage, '<none>') AS stage,
               coalesce(l.verdict, '<none>') AS verdict, l.exit_code, l.finished_at,
               l.passed, l.failed, coalesce(l.killer, '') AS killer, l.killer_reason,
               l.killer_cap_s, l.killer_cap_mb, l.killer_peak_mb,
               round(l.killed_s_value, 1) AS killed_s, l.killed_count,
               string_agg(f.issue, '; ' ORDER BY f.issue) AS issues
        FROM labelled l JOIN flagged f USING (run_id)
        GROUP BY l.run_id, l.started_at, l.stage, l.verdict, l.exit_code, l.finished_at,
                 l.passed, l.failed, l.killer, l.killer_reason, l.killer_cap_s,
                 l.killer_cap_mb, l.killer_peak_mb, l.killed_s_value, l.killed_count
        ORDER BY l.started_at DESC NULLS LAST, l.run_id LIMIT $limit
        """,
        (
            "run_id",
            "started_at",
            "stage",
            "verdict",
            "exit_code",
            "finished_at",
            "passed",
            "failed",
            "killer",
            "killer_reason",
            "killer_cap_s",
            "killer_cap_mb",
            "killer_peak_mb",
            "killed_s",
            "killed_count",
            "issues",
        ),
    ),
}
