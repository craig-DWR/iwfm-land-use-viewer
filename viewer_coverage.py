"""Calendar-year coverage selection for standalone land-use viewer exports."""

from copy import deepcopy
from datetime import date


def _period_endpoint(endpoints: list[str], day: str) -> str | None:
    """Return the source endpoint active on a day, if one is stored."""
    return next((endpoint for endpoint in endpoints if endpoint > day), None)


def prepare_export_manifest(
    snapshot_manifest: dict,
    start_year: int | None,
    end_year: int | None,
) -> dict:
    """Describe a standalone export period without changing the source snapshot.

    Explicit bounds select complete calendar years inside the snapshot's
    configured map-year range. Source rows remain keyed by their original
    IWFM interval endpoints; the final row may be used only to establish
    values through the requested exclusive upper boundary.
    """
    original_start = snapshot_manifest["start_year"]
    original_end = snapshot_manifest["last_year"]
    if start_year is not None and (type(start_year) is not int or not 1 <= start_year <= 9999):
        raise ValueError("Export start year must be an integer calendar year")
    if end_year is not None and (type(end_year) is not int or not 1 <= end_year <= 9998):
        raise ValueError("Export end year must be an integer calendar year from 1 through 9998")

    effective_start = original_start if start_year is None else start_year
    effective_end = original_end if end_year is None else end_year
    if effective_start < original_start or effective_start > original_end:
        raise ValueError(
            f"Export start year {effective_start} is outside snapshot map coverage "
            f"{original_start}–{original_end}"
        )
    if effective_end < original_start or effective_end > original_end:
        raise ValueError(
            f"Export end year {effective_end} is outside snapshot map coverage "
            f"{original_start}–{original_end}"
        )
    if effective_start > effective_end:
        raise ValueError(f"Export start year {effective_start} is after end year {effective_end}")

    chart_start = date(effective_start, 1, 1).isoformat()
    chart_end_exclusive = (
        date(effective_end + 1, 1, 1).isoformat() if end_year is not None else None
    )
    authoritative_start = (snapshot_manifest.get("input_reader", {}).get("coverage_start") or "")[
        :10
    ]
    if authoritative_start and chart_start < authoritative_start:
        raise ValueError(
            f"Export start {chart_start} precedes authoritative input coverage "
            f"beginning {authoritative_start}"
        )

    restricted = start_year is not None or end_year is not None
    snapshot_dates = snapshot_manifest["dates"]
    selected_dates = {}
    source_coverage = {}
    for source, endpoints in snapshot_dates.items():
        if not endpoints or endpoints != sorted(set(endpoints)):
            raise ValueError(
                f"{source}: snapshot endpoints must be nonempty and strictly increasing"
            )

        first_active = _period_endpoint(endpoints, chart_start)
        if first_active is None:
            raise ValueError(
                f"{source}: no stored input interval covers export start {chart_start}"
            )
        for year in {effective_start, effective_end}:
            map_day = f"{year:04d}-07-01"
            if _period_endpoint(endpoints, map_day) is None:
                raise ValueError(f"{source}: no stored input interval covers July 1, {year}")

        first_index = endpoints.index(first_active)
        last_index = len(endpoints) - 1
        if end_year is not None:
            final_day = f"{effective_end:04d}-12-31"
            final_active = _period_endpoint(endpoints, final_day)
            if final_active is None:
                raise ValueError(
                    f"{source}: no stored input interval covers the full export end year "
                    f"{effective_end}; an endpoint after {final_day} is required"
                )
            last_index = endpoints.index(final_active)

        chosen = endpoints[first_index : last_index + 1] if restricted else list(endpoints)
        selected_dates[source] = chosen
        first_interval_start = None
        if restricted:
            first_interval_start = endpoints[first_index - 1] if first_index else None
        source_coverage[source] = {
            "first_included_endpoint": chosen[0],
            "first_interval_start": first_interval_start,
            "last_included_endpoint": chosen[-1],
            "chart_end_exclusive": chart_end_exclusive,
        }

    manifest = deepcopy(snapshot_manifest)
    common_viewer_end = chart_end_exclusive or snapshot_manifest.get("coverage_end")
    manifest["snapshot_coverage"] = {
        "authoritative_start": authoritative_start or None,
        "map_display_years": {"start_year": original_start, "end_year": original_end},
        "source_endpoints": {source: list(dates) for source, dates in snapshot_dates.items()},
        "common_map_end": snapshot_manifest.get("coverage_end"),
    }
    manifest["export_coverage"] = {
        "restricted": restricted,
        "requested": {"start_year": start_year, "end_year": end_year},
        "effective": {
            "chart_start": chart_start,
            "chart_end_exclusive": chart_end_exclusive,
            "common_end_exclusive": common_viewer_end,
            "map_display_years": {
                "start_year": effective_start,
                "end_year": effective_end,
            },
        },
        "sources": source_coverage,
    }
    manifest["dates"] = selected_dates
    manifest["start_year"] = effective_start
    manifest["last_year"] = effective_end
    if restricted:
        manifest["coverage_end"] = common_viewer_end
    return manifest
