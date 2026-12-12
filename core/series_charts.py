"""Self-contained Figure 4 charts for the script-free proposal."""
from html import escape
from math import ceil, floor, log10

from time_series import fault_channel

EPS = 1e-6
DESIGNS = {"original": "Original design", "joint": "Multi-scenario design"}
TITLES = {
    "winter_observed": "Winter weather", "summer_observed": "Summer weather",
    "inference_peak": "Inference demand peak", "heat_wave": "Heat wave",
    "cold_wave": "Cold wave", "low_solar": "Low solar irradiance",
    "price_surge": "Electricity price surge", "grid_outage": "Grid outage",
    "pv_string_loss": "PV string loss", "inverter_derate": "Inverter derating",
    "battery_failure": "Battery failure", "ups_failure_with_grid_trip": "UPS failure with grid trip",
    "diesel_failure_with_grid_trip": "Diesel failure with grid trip",
    "one_transformer_failure": "One transformer fails",
    "synchronous_gpu_power_p95": "Synchronous GPU power spike (P95)",
}
LABELS = {
    "pv_available_kw": "PV available (kW)", "grid_kw": "Grid import (kW)",
    "temperature_c": "Indoor temperature (°C)", "excess": "Original limit exceedance (°C)",
    "avoided": "Grid import avoided (kW)", "load_kw": "Required power (kW)",
    "battery_kw": "Battery discharge (kW)", "energy_kwh": "Battery energy (kWh)",
    "pv_kw": "PV supplied (kW)", "diesel_kw": "Diesel output (kW)",
    "unserved_kw": "Unserved power (kW)",
}

CHART_CSS = """
.series{font-variant-numeric:tabular-nums;margin:24px 0}
.series details{border-top:1px solid #d6e2e2}
.series summary{cursor:pointer;padding:14px 0;color:#125f56;font-weight:650}
.series summary:hover{text-decoration:underline}
.series summary span{float:right;font-weight:400;font-size:13px;color:#475d68}
.series p{margin:0 0 12px}
.series .key{display:flex;gap:8px 22px;flex-wrap:wrap;font-size:13px;margin-bottom:14px}
.key i:before{content:"";display:inline-block;width:30px;vertical-align:middle;margin-right:7px}
.key i{font-style:normal}
.key .original:before{border-top:2px dashed #525d60}
.key .joint:before{border-top:3px solid #137866}
.key .limit:before{border-top:2px dotted #a54738}
.plots{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:18px 28px;margin-bottom:22px}
.plots figure{margin:0;min-width:0;max-width:580px;break-inside:avoid}
.plots figcaption{font-size:14px;font-weight:600}
.plots svg{display:block;width:100%;font:14px system-ui,sans-serif;fill:#475963}
.plots .original{stroke:#525d60;stroke-dasharray:6 4;stroke-width:1.8}
.plots .joint{stroke:#137866;stroke-width:3}
.plots .limit{stroke:#a54738;stroke-dasharray:2 4;stroke-width:1.6}
.plots h4{margin:0 0 12px}
@media(max-width:600px){main{padding:12px 6px}header,section{padding:14px}.series summary span{float:none;display:block}}
@media print{.series details::details-content{content-visibility:visible;display:block}
.series summary,.plots h4{break-after:avoid}.plots{grid-template-columns:1fr 1fr}}
"""


def scale(values, thermal):
    low, high = min(values), max(values)
    if thermal:
        low, high = low - .3, high + .3
    else:
        low, high = min(low, 0), max(high, 0)
    rough = (high - low) / 4
    magnitude = 10 ** floor(log10(rough))
    step = next(k * magnitude for k in (1, 2, 2.5, 5, 10) if k * magnitude >= rough)
    return [i * step for i in range(floor(low / step), ceil(high / step) + 1)]


def panel(key, lines, duration, axis, limits=(), shared=()):
    """Power is interval-based. Temperature and energy include the initial state."""
    values = [v for line in lines.values() for v in line if abs(v) > EPS]
    if not values:
        return ""
    ticks = scale([*values, *limits, *shared], key == "temperature_c")

    def y(value):
        return 164 - 148 * (value - ticks[0]) / (ticks[-1] - ticks[0])

    title = LABELS[key]
    parts = [f'<figure><figcaption>{title}</figcaption>',
             f'<svg role="img" aria-label="{title} by {axis.lower()}" viewBox="0 0 440 214">']
    for tick in ticks:
        pos = y(tick)
        color = "#a8b7ba" if tick == 0 else "#e1e8e8"
        parts.append(f'<path d="M66 {pos:.2f}H424" stroke="{color}"/>'
                     f'<text x="58" y="{pos+5:.2f}" text-anchor="end">{tick:g}</text>')
    for i in range(5):
        parts.append(f'<text x="{66+358*i/4}" y="185" text-anchor="middle">{duration*i/4:g}</text>')
    parts.append(f'<text x="245" y="208" text-anchor="middle">{axis}</text>')
    for design, data in reversed(lines.items()):
        data = [v if abs(v) > EPS else 0 for v in data]
        if key == "avoided":
            for i, value in enumerate(data):
                bar = "#137866" if value >= 0 else "#a54738"
                parts.append(f'<rect x="{66+358*(i+.085)/24:.2f}" y="{y(max(0,value)):.2f}" '
                             f'width="12.38" height="{abs(y(value)-y(0)):.2f}" fill="{bar}">'
                             f'<title>Hour {i} · {value:.3f} kW</title></rect>')
            continue
        path = [f"M66 {y(data[0]):.2f}"]
        if key in ("temperature_c", "energy_kwh"):
            for i, value in enumerate(data[1:], 1):
                path.append(f"L{66+358*i/(len(data)-1):.2f} {y(value):.2f}")
        else:
            for i, value in enumerate(data[1:], 1):
                if value != data[i-1]:
                    path.append(f"H {66+358*i/len(data):.2f} V {y(value):.2f}")
            path.append("H424")
        parts.append(f'<path class="{design}" fill="none" d="{"".join(path)}">'
                     f'<title>{DESIGNS[design]} · {min(data):,.2f} to {max(data):,.2f}</title></path>')
    for limit in sorted(set(limits)):
        parts.append(f'<path class="limit" d="M66 {y(limit):.2f}H424"><title>{limit:g}</title></path>')
    parts.append("</svg></figure>")
    return "".join(parts)


def legend(curves, limit=""):
    labels = [f'<i class="{key}">{name}</i>' for key, name in DESIGNS.items() if key in curves]
    if limit:
        labels.append(f'<i class="limit">{limit}</i>')
    return '<div class="key">' + "".join(labels) + '</div>'


def columns(curves, key):
    return {design: trace[key] for design, trace in curves.items()}


def stress_chart(name, curves, limit):
    def plot(key, limits=()):
        return panel(key, columns(curves, key), 24, "Hour of day", limits)

    panels = [plot("pv_available_kw"), plot("grid_kw")]
    note = ""
    original = curves.get("original", {})
    if "relaxed_limit_c" in original:
        excess = [max(t - limit, 0) for t in original["temperature_c"][1:]]
        note = (f'<p>The original design was infeasible at {limit:g} °C. Its dashed curves use a '
                f'{original["relaxed_limit_c"]:.2f} °C limit for diagnosis. '
                f'{sum(x > EPS for x in excess)} hours exceeded the original limit.</p>')
        panels.append(panel("excess", {"original": excess}, 24, "Hour of day"))
    elif len(curves) == 2:
        delta = [a-b for a, b in zip(original["grid_kw"], curves["joint"]["grid_kw"])]
        panels.append(panel("avoided", {"joint": delta}, 24, "Hour of day"))
    # The reference omits the coincident low-solar profiles. Retain them if they diverge.
    temps = columns(curves, "temperature_c")
    overlap = (len(temps) == 2 and all(abs(a-b) <= EPS for a, b in zip(temps["original"], temps["joint"])))
    show_temp = name != "low_solar" or not overlap
    if show_temp:
        panels.append(plot("temperature_c", [limit]))
    key = legend(curves, f"{limit:g} °C limit" if show_temp else "")
    return note + key + '<div class="plots">' + "".join(panels) + '</div>'


def fault_chart(kind, curves, minutes):
    channel = fault_channel(kind)
    duration, axis = (60, "Elapsed time (s)") if minutes == 1 else (minutes, "Elapsed time (min)")
    floors = [c["floor_kwh"] for c in curves.values()]
    panels = [panel(key, columns(curves, key), duration, axis, floors if key == "energy_kwh" else ())
              for key in ("load_kw", channel, "energy_kwh", "unserved_kw")]
    note = ""
    if kind == "ups":
        gaps = [f'{DESIGNS[d]} {c["ups_shortfall_kwh"]:.2f} kWh' for d, c in curves.items()]
        note = "<p>UPS bridge shortfall · " + " · ".join(gaps) + "</p>"
    key = legend(curves, "Battery reserve" if panels[2] else "")
    return note + key + '<div class="plots">' + "".join(panels) + '</div>'


def diesel_chart(states, minutes):
    note = ("<p>Neither design has a generator. This sensitivity adds one 1 MW generator "
            "and 1,080 L of fuel to each audited design for the same outage.</p>")
    plots = []
    for state, curves in states.items():
        parts = [f"<h4>Diesel {state}</h4>"]
        for key in ("battery_kw", "energy_kwh", "diesel_kw", "unserved_kw"):
            other = [v for group in states.values() for c in group.values() for v in c[key]]
            limits = [c["floor_kwh"] for c in curves.values()] if key == "energy_kwh" else ()
            parts.append(panel(key, columns(curves, key), minutes, "Elapsed time (min)", limits, other))
        plots.append("<div>" + "".join(parts) + "</div>")
    return note + legend(states["available"], "Battery reserve") + '<div class="plots">' + "".join(plots) + '</div>'


def render_series(study, group, context):
    series = study.get("time_series")
    if not series:
        return ""
    stress = group == "stress"
    title = "Hourly stress profiles" if stress else "Fault replay profiles"
    intro = ("Each design keeps its equipment fixed. The multi-scenario design shares one set of "
             "capacities across all stress days. Bars show original minus multi-scenario grid import."
             if stress else "Each design starts from its own summer schedule. Power stays constant "
             "within each minute. Battery energy includes the starting value.")
    site = (context.get("research", {}).get("point") or {}).get("name", "Site")
    facts = context["facts"]
    basis = f'{site} · {facts["gpu_count"]:,} GPUs · {facts["grid_kw"]:,} kW grid limit'
    blocks = [f'<div class="series" id="{group}-series"><h3>{title}</h3>'
              f'<p><strong>{escape(basis)}</strong></p><p>{intro} '
              'Panels with only zero values are omitted.</p>']
    for index, row in enumerate(study[group]):
        event = row if stress else row["event"]
        name = event["name"]
        curves = series[group][name]
        subtitle = "24 hours" if stress else f'{event["start_hour"]:02d}:00 start · {event["duration_min"]} min'
        opened = " open" if index == 0 else ""
        blocks.append(f'<details{opened}><summary>{escape(TITLES[name])}<span>{subtitle}</span></summary>')
        if not stress and event["kind"] == "diesel" and "diesel_sensitivity" in series:
            blocks.append("<h4>Installed design · Not applicable</h4><h4>Optional generator sensitivity</h4>")
            blocks.append(diesel_chart(series["diesel_sensitivity"], event["duration_min"]))
        else:
            for design, label in DESIGNS.items():
                if design not in curves:
                    blocks.append(f'<p>{label} has no applicable audited profile for this case.</p>')
            if curves:
                if stress:
                    blocks.append(stress_chart(name, curves, series["limit_c"]))
                else:
                    blocks.append(fault_chart(event["kind"], curves, event["duration_min"]))
        blocks.append("</details>")
    return "".join(blocks) + "</div>"
