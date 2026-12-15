"""Verified, per-proposal dispatch and replay data for the Figure 4 comparisons."""
from dataclasses import replace

from solver import certified
from v4_faults import event_catalog, replay
from v4_scenarios import adapt_for_variant


def fault_channel(kind):
    return {"pv": "pv_kw", "inverter": "pv_kw", "transformer": "grid_kw",
            "power_spike": "grid_kw", "diesel": "diesel_kw"}.get(kind, "battery_kw")


def hourly_values(frame):
    rows = frame.sort_values("hour")
    if rows.hour.tolist() != list(range(24)):
        raise ValueError("Incomplete stress day")
    return {
        "pv_available_kw": rows.pv_available.tolist(),
        "grid_kw": rows.grid.tolist(),
        "temperature_c": [float(rows.temp_before.iloc[0]), *rows.temp.tolist()],
    }


def relaxed_heat_wave(boundary, scenario, capacities, solve):
    """Hold equipment fixed and bracket a feasible limit to within 0.05 °C."""
    lower, upper = boundary.hard_temp_c, 50.
    if lower >= upper:
        return None

    def trial(limit):
        return solve(replace(boundary, hard_temp_c=limit), [scenario], capacities)

    result, frame, _ = trial(upper)
    if not result["verified_feasible"]:
        return None
    while upper - lower > .05:
        midpoint = (upper + lower) / 2
        result, candidate, _ = trial(midpoint)
        if result["verified_feasible"]:
            upper, frame = midpoint, candidate
        elif result["status"] == "infeasible":
            lower = midpoint
        else:
            return None
    if frame.temp.max() <= boundary.hard_temp_c + 1e-6:
        return None
    return {**hourly_values(frame), "relaxed_limit_c": upper}


def fault_values(packs, event, power):
    curves = {}
    for name, pack in packs.items():
        result = replay(pack, event, power, scenario="summer", return_trace=True)
        if not result["verification_passed"]:
            continue
        trace = result["trace"]
        fields = {"load_kw", fault_channel(event["kind"]), "unserved_kw"}
        if event["kind"] == "diesel":
            fields.add("battery_kw")
        if event["kind"] == "grid":
            fields.add("diesel_kw")
        curves[name] = {
            **{key: [row[key] for row in trace] for key in sorted(fields)},
            "energy_kwh": [result["initial_soc_kwh"], *[row["battery_soc_kwh"] for row in trace]],
            "floor_kwh": result["battery_floor_kwh"],
            "ups_shortfall_kwh": result["ups_bridge_shortfall_kwh"],
        }
    return curves


def collect_series(boundary, features, normal, cases, base, joint_normal, study,
                   dispatches, backend, variant):
    def solve(limits, scenarios, capacities):
        return certified(limits, scenarios, (1, 0, 0, 0), fixed=capacities,
                         variant=variant, features=features, backend=backend)

    joint = study["stress_joint_redesign"]
    stress = {}
    for case, status in zip(cases, study["stress"]):
        name = case["name"]
        scenario = adapt_for_variant(case["scenario"], variant)
        curves = {}
        if name in dispatches:
            curves["original"] = hourly_values(dispatches[name])
        elif name == "heat_wave" and status["solver_status"] == "infeasible":
            diagnostic = relaxed_heat_wave(boundary, scenario, base[0]["capacities"], solve)
            if diagnostic:
                curves["original"] = diagnostic
        if joint["verified"]:
            # Reoptimize each isolated day with the shared capacities frozen.
            result, frame, _ = solve(boundary, [scenario], joint["capacities"])
            if result["verified_feasible"]:
                curves["joint"] = hourly_values(frame)
        stress[name] = curves

    packs = {"original": base}
    if joint_normal is not None:
        packs["joint"] = joint_normal
    power = features["power"]
    events = event_catalog()
    faults = {event["name"]: fault_values(packs, event, power) for event in events}
    series = {"limit_c": boundary.hard_temp_c, "stress": stress, "faults": faults}

    # The sensitivity is separate from the installed-equipment test.
    if boundary.allow_diesel and len(packs) == 2 and all(
            pack[0]["capacities"]["diesel_units"] < .5 for pack in packs.values()):
        equipped = {}
        for name, pack in packs.items():
            fixed = {**pack[0]["capacities"], "diesel_units": 1., "fuel_litres": 1080.}
            candidate = solve(boundary, normal, fixed)
            if candidate[0]["verified_feasible"]:
                equipped[name] = candidate
        if len(equipped) == len(packs):
            outage = next(event for event in events if event["kind"] == "grid")
            failure = next(event for event in events if event["kind"] == "diesel")
            available = {**outage, "start_hour": failure["start_hour"],
                         "duration_min": failure["duration_min"]}
            series["diesel_sensitivity"] = {
                "available": fault_values(equipped, available, power),
                "failed": fault_values(equipped, failure, power),
            }
    return series
