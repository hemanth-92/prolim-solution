"""Data-quality checks: SQL files that SELECT the rows violating a rule.

Each file in sql/checks/ is one check, with a small comment header:

    -- severity: error | warn
    -- description: what the rule guarantees
    SELECT ... -- rows that break the rule (zero rows = pass)

`error` failures make `ci-scraper sf-check` exit non-zero; `warn` failures are reported only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ci_scraper.errors import ConfigError

_HEADER = re.compile(r"^--\s*(severity|description)\s*:\s*(.+?)\s*$", re.I | re.M)
SEVERITIES = ("error", "warn")


@dataclass
class Check:
    name: str
    severity: str
    description: str
    sql: str


@dataclass
class CheckResult:
    check: Check
    status: str          # PASS | WARN | FAIL | ERROR
    violations: int = 0
    sample: tuple | None = None
    error: str | None = None

    @property
    def message(self) -> str:
        if self.status == "ERROR":
            return f"could not run: {self.error}"
        if self.status == "PASS":
            return self.check.description
        sample = f"  e.g. {self.sample}" if self.sample else ""
        return f"{self.violations} violation(s): {self.check.description}{sample}"


def parse_check(path: Path) -> Check:
    text = path.read_text(encoding="utf-8")
    meta = {k.lower(): v for k, v in _HEADER.findall(text)}
    severity = meta.get("severity", "error").lower()
    if severity not in SEVERITIES:
        raise ConfigError(f"{path.name}: severity must be one of {SEVERITIES}, got {severity!r}")
    sql = text.strip().rstrip(";").strip()
    if not re.search(r"\b(select|with)\b", sql, re.I):
        raise ConfigError(f"{path.name}: no SELECT found")
    return Check(path.stem, severity, meta.get("description", path.stem), sql)


def load_checks(checks_dir: Path) -> list[Check]:
    files = sorted(checks_dir.glob("*.sql"))
    if not files:
        raise ConfigError(f"No checks found in {checks_dir}")
    return [parse_check(f) for f in files]


def run_checks(conn, checks: list[Check], sample_rows: int = 1) -> list[CheckResult]:
    results = []
    for check in checks:
        cur = conn.cursor()
        try:
            # The count over all violating rows, with the first of them as a sample.
            cur.execute(f"SELECT COUNT(*) OVER () AS CI_VIOLATIONS, v.* FROM (\n{check.sql}\n) v LIMIT 1")
            rows = cur.fetchall()
            if not rows:
                results.append(CheckResult(check, "PASS"))
            else:
                status = "FAIL" if check.severity == "error" else "WARN"
                count, *first = rows[0]
                sample = tuple(str(v)[:80] for v in first) if sample_rows else None
                results.append(CheckResult(check, status, int(count), sample))
        except Exception as e:  # noqa: BLE001 - a broken check must not hide the others
            results.append(CheckResult(check, "ERROR", error=str(e).splitlines()[0][:200]))
        finally:
            cur.close()
    return results


def persist_results(conn, results: list[CheckResult]) -> str:
    """Store one batch of results in RAW.QUALITY_RESULTS (for the dashboard). Returns batch id."""
    import uuid

    batch_id = uuid.uuid4().hex
    cur = conn.cursor()
    try:
        cur.executemany(
            "INSERT INTO RAW.QUALITY_RESULTS (BATCH_ID, CHECK_NAME, SEVERITY, STATUS, VIOLATIONS, MESSAGE) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [(batch_id, r.check.name, r.check.severity, r.status, r.violations, r.message[:2000])
             for r in results],
        )
    finally:
        cur.close()
    return batch_id
