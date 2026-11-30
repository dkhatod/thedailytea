"""What a reel frame fired, read from PagePlan reasons and form marks.

The witness names no route or recipe in code. It collects the structured decisions
the engine emitted, groups them by the route id those decisions state, and keeps a
refusal when no route fired.
"""

from __future__ import annotations

from typing import Any


def _reason(kind: str, code: str, params: dict[str, Any]) -> dict[str, Any]:
    return {"kind": kind, "code": code, "params": params}


def _plan_reasons(bundle: dict[str, Any], frame: dict[str, Any]) -> list[dict[str, Any]]:
    reasons: list[dict[str, Any]] = []
    plan = frame.get("plan") or {}
    for finding in plan.get("findings", []):
        reasons.append(
            _reason(
                str(finding.get("kind", "plan")),
                str(finding["code"]),
                dict(finding.get("params", {})),
            )
        )
    for finding in bundle.get("findings", []):
        if finding.get("frame_id") != frame["frame"]["frame_id"]:
            continue
        reasons.append(
            _reason(
                str(finding.get("source", "critic")),
                str(finding["code"]),
                dict(finding.get("params", {})),
            )
        )
    editorial = bundle.get("editorial") or {}
    for feature in editorial.get("features", []):
        for reason in feature.get("reasons", []):
            reasons.append(
                _reason(
                    str(reason.get("kind", "signal")),
                    str(reason["code"]),
                    dict(reason.get("params", {})),
                )
            )
    for group in ("desk_reasons", "rundown_reasons"):
        for reason in (editorial.get(group) or {}).values():
            reasons.append(
                _reason(
                    str(reason.get("kind", "editor")),
                    str(reason["code"]),
                    dict(reason.get("params", {})),
                )
            )
    return reasons


def routes_report(bundle: dict[str, Any], frame_id: str) -> dict[str, Any]:
    """One frame's fired routes, recipes, refusal and the reason codes behind them.

    A fallback that replaces route selection is a decision too. When no route
    fired, it is reported as one refused row with its structured reason codes,
    so a composed page with `route=None` is visible in the route table.
    """
    frame = next(
        (one for one in bundle.get("frames", []) if one["frame"]["frame_id"] == frame_id), None
    )
    if frame is None:
        raise ValueError(f"bundle has no frame {frame_id!r}")
    reasons = _plan_reasons(bundle, frame)
    routes: dict[str, dict[str, Any]] = {}
    recipes: list[dict[str, Any]] = []
    refusal_reasons: list[str] = []
    fallback: dict[str, Any] | None = None

    art = (bundle.get("editorial") or {}).get("art") or {}
    route = art.get("route")
    if isinstance(route, dict):
        route_id = route.get("route_id")
        if isinstance(route_id, str) and route_id:
            routes.setdefault(
                route_id, {"route_id": route_id, "reason_codes": [], "forms": [], "rungs": []}
            )["reason_codes"].extend(
                str(reason.get("code")) for reason in route.get("reasons", [])
            )
        for reason in route.get("reasons", []):
            reasons.append(
                _reason(
                    str(reason.get("kind", "editor")),
                    str(reason.get("code", "")),
                    dict(reason.get("params", {})),
                )
            )
    for form in art.get("forms", []):
        if not isinstance(form, dict):
            continue
        route_id = form.get("route_id")
        if not isinstance(route_id, str) or not route_id:
            continue
        chosen = routes.setdefault(
            route_id, {"route_id": route_id, "reason_codes": [], "forms": [], "rungs": []}
        )
        if form.get("form") and form["form"] not in chosen["forms"]:
            chosen["forms"].append(form["form"])
        chosen["reason_codes"].extend(
            str(reason.get("code")) for reason in form.get("reasons", [])
        )
        for reason in form.get("reasons", []):
            reasons.append(
                _reason(
                    str(reason.get("kind", "art")),
                    str(reason.get("code", "")),
                    dict(reason.get("params", {})),
                )
            )
    if isinstance(art.get("fallback"), dict):
        fallback = art["fallback"]
        refusal_reasons.append(str(fallback.get("code", "route.fallback")))

    for reason in reasons:
        code, params = reason["code"], reason["params"]
        route_id = params.get("route_id")
        if isinstance(route_id, str) and route_id:
            route = routes.setdefault(
                route_id,
                {"route_id": route_id, "reason_codes": [], "forms": [], "rungs": []},
            )
            route["reason_codes"].append(code)
            form = params.get("form")
            if isinstance(form, str) and form not in route["forms"]:
                route["forms"].append(form)
            if "rung" in params and params["rung"] not in route["rungs"]:
                route["rungs"].append(params["rung"])
        if "recipe" in code or "recipe" in params or ("drawer" in params and route_id):
            recipes.append(reason)
        if code.startswith("route.fallback") or code.startswith("composition.unaffordable"):
            refusal_reasons.append(code)

    plan = frame.get("plan") or {}
    for page in plan.get("pages", []):
        for primitive in page.get("primitives", []):
            mark = primitive.get("form")
            if not isinstance(mark, dict):
                continue
            route_id = mark.get("route_id")
            if not isinstance(route_id, str) or not route_id:
                continue
            route = routes.setdefault(
                route_id,
                {"route_id": route_id, "reason_codes": [], "forms": [], "rungs": []},
            )
            form = mark.get("form")
            if isinstance(form, str) and form not in route["forms"]:
                route["forms"].append(form)

    refusal = frame.get("refusal")
    if fallback is not None and not routes and refusal is None:
        code = str(fallback.get("code") or "route.fallback")
        routes[code] = {
            "route_id": code,
            "reason_codes": sorted(set(refusal_reasons)),
            "forms": [],
            "rungs": [],
            "status": "refused",
        }
        refusal = {"kind": "editor", "code": code, "params": dict(fallback.get("params", {}))}

    for route in routes.values():
        route["reason_codes"] = sorted(set(route["reason_codes"]))
    return {
        "frame": frame_id,
        "refusal": refusal,
        "refusal_reasons": sorted(set(refusal_reasons)),
        "routes": [routes[key] for key in sorted(routes)],
        "recipes": recipes,
        "reasons": reasons,
    }
