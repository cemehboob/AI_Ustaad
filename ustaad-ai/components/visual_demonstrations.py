"""Interactive Graphical Demonstrations (Plotly) placed above Educational Simulation Studio.

Only renders when a lesson genuinely benefits from a visual/graphical demonstration
(Mathematics, Physics, quantitative Science/Economics/GK). Purely textual lessons
(e.g. Urdu grammar, English greetings, Islamiat ethics) skip this block so their
simulation stays cleanly textual.
"""

from __future__ import annotations

import math

import plotly.graph_objects as go
import streamlit as st

from models.schemas import Lesson, Locale

GRAPHICAL_LESSON_IDS: frozenset[str] = frozenset(
    {
        "math-l1-place-value",
        "math-l2-fractions-sharing",
        "math-l3-percentages-budget",
        "science-l1-states-of-matter",
        "science-l3-renewable-energy",
        "physics-l1-forces-motion",
        "physics-l2-light-sound",
        "physics-l3-electricity-safety",
        "social-l3-needs-wants-economics",
        "gk-l1-solar-system",
        "gk-l2-world-continents",
    }
)


def has_graphical_demo(lesson: Lesson) -> bool:
    return lesson.id in GRAPHICAL_LESSON_IDS or lesson.subject_slug in {"math", "physics"}


def render_lesson_visual_demo(lesson: Lesson, locale: Locale) -> bool:
    """Render an interactive Plotly graphical demonstration above Simulation Studio if applicable."""
    if not has_graphical_demo(lesson):
        return False

    heading = (
        "انٹرایکٹو گرافیکل مظاہرہ"
        if locale == Locale.UR
        else "Interactive Graphical Demonstration"
    )
    with st.container(border=True):
        st.markdown(f"#### 📊 {heading}")
        lid = lesson.id

        if lid == "math-l1-place-value":
            c1, c2, c3 = st.columns(3)
            h = c1.slider("Hundreds (×100)", 0, 9, 3, key=f"vis_{lid}_h")
            t_val = c2.slider("Tens (×10)", 0, 9, 2, key=f"vis_{lid}_t")
            o = c3.slider("Ones (×1)", 0, 9, 6, key=f"vis_{lid}_o")
            total = h * 100 + t_val * 10 + o
            st.caption(f"Expanded Form: **{h * 100} + {t_val * 10} + {o} = {total} PKR**")
            fig = go.Figure(
                data=[
                    go.Bar(
                        x=["Hundreds", "Tens", "Ones"],
                        y=[h * 100, t_val * 10, o],
                        marker_color=["#0F766E", "#0284C7", "#D97706"],
                        text=[str(h * 100), str(t_val * 10), str(o)],
                        textposition="auto",
                    )
                ]
            )
            fig.update_layout(height=260, yaxis_title="Value (PKR)", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "math-l2-fractions-sharing":
            c1, c2 = st.columns(2)
            den = c1.slider("Equal Parts (Denominator)", 2, 12, 4, key=f"vis_{lid}_d")
            num = c2.slider("Selected Parts (Numerator)", 0, den, min(2, den), key=f"vis_{lid}_n")
            st.caption(f"Fraction: **{num}/{den}** = **{num / den:.2f}** ({(num / den) * 100:.1f}%)")
            fig = go.Figure(
                data=[
                    go.Pie(
                        labels=[f"Selected ({num}/{den})", f"Remaining ({den - num}/{den})"],
                        values=[num, max(0, den - num)],
                        marker_colors=["#0F766E", "#CBD5E1"],
                        hole=0.35,
                    )
                ]
            )
            fig.update_layout(height=270, margin=dict(l=20, r=20, t=20, b=20))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "math-l3-percentages-budget":
            c1, c2 = st.columns(2)
            price = c1.slider("Original Amount (PKR)", 100, 5000, 1000, 100, key=f"vis_{lid}_p")
            pct = c2.slider("Discount / Saving (%)", 0, 80, 25, 5, key=f"vis_{lid}_pct")
            disc = price * pct / 100.0
            final_price = price - disc
            st.caption(f"{pct}% of {price} = **{disc:.0f} PKR** • Final Price = **{final_price:.0f} PKR**")
            fig = go.Figure(
                data=[
                    go.Bar(
                        x=[f"Discount/Saving ({pct}%)", "Remaining / Sale Price"],
                        y=[disc, final_price],
                        marker_color=["#D97706", "#0F766E"],
                        text=[f"{disc:.0f}", f"{final_price:.0f}"],
                        textposition="auto",
                    )
                ]
            )
            fig.update_layout(height=260, yaxis_title="PKR", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "science-l1-states-of-matter":
            temp = st.slider("Water Temperature (°C)", -20, 120, 25, 5, key=f"vis_{lid}_temp")
            state = "Solid (Ice)" if temp <= 0 else ("Gas (Steam)" if temp >= 100 else "Liquid (Water)")
            st.caption(f"At **{temp}°C**, pure water is in the **{state}** state.")
            temps = [-20, 0, 25, 50, 75, 100, 120]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=list(range(len(temps))), y=temps, mode="lines+markers", name="Heating Curve", line=dict(color="#0284C7", width=3)))
            fig.add_hline(y=temp, line_dash="dash", line_color="#D97706", annotation_text=f"Current: {temp}°C ({state})")
            fig.update_layout(height=260, xaxis_title="Heat Energy Added", yaxis_title="Temperature (°C)", margin=dict(l=20, r=20, t=25, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "science-l3-renewable-energy":
            bulbs = st.slider("Number of Household Bulbs", 1, 15, 5, key=f"vis_{lid}_b")
            old_w = bulbs * 60
            led_w = bulbs * 10
            st.caption(f"Switching {bulbs} bulbs to LED saves **{old_w - led_w} Watts** ({((old_w - led_w) / old_w) * 100:.0f}% reduction).")
            fig = go.Figure(
                data=[
                    go.Bar(
                        x=["Old Filament Bulbs (60W each)", "LED Bulbs (10W each)"],
                        y=[old_w, led_w],
                        marker_color=["#DC2626", "#0F766E"],
                        text=[f"{old_w} W", f"{led_w} W"],
                        textposition="auto",
                    )
                ]
            )
            fig.update_layout(height=260, yaxis_title="Power (Watts)", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "physics-l1-forces-motion":
            c1, c2 = st.columns(2)
            spd = c1.slider("Speed (km/h)", 10, 120, 60, 10, key=f"vis_{lid}_s")
            hrs = c2.slider("Travel Time (hours)", 1, 8, 3, key=f"vis_{lid}_hr")
            ts = list(range(0, hrs + 1))
            ds = [spd * t for t in ts]
            st.caption(f"Distance = Speed × Time = {spd} × {hrs} = **{spd * hrs} km**")
            fig = go.Figure(data=[go.Scatter(x=ts, y=ds, mode="lines+markers", line=dict(color="#0F766E", width=3))])
            fig.update_layout(height=260, xaxis_title="Time (hours)", yaxis_title="Distance (km)", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "physics-l2-light-sound":
            c1, c2 = st.columns(2)
            freq = c1.slider("Wave Frequency (Hz)", 1, 6, 2, key=f"vis_{lid}_f")
            amp = c2.slider("Wave Amplitude (Loudness)", 1, 5, 2, key=f"vis_{lid}_a")
            xs = [i * 0.05 for i in range(126)]
            ys = [amp * math.sin(freq * x) for x in xs]
            fig = go.Figure(data=[go.Scatter(x=xs, y=ys, mode="lines", line=dict(color="#0284C7", width=3))])
            fig.update_layout(height=250, xaxis_title="Time", yaxis_title="Vibration Amplitude", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "physics-l3-electricity-safety":
            res = st.slider("Resistance R (Ohms)", 1, 20, 6, key=f"vis_{lid}_r")
            currents = list(range(0, 6))
            volts = [i * res for i in currents]
            st.caption(f"Ohm's Law: **V = I × {res}Ω** (at I = 2A → V = **{2 * res}V**)")
            fig = go.Figure(data=[go.Scatter(x=currents, y=volts, mode="lines+markers", line=dict(color="#D97706", width=3))])
            fig.update_layout(height=260, xaxis_title="Current I (Amps)", yaxis_title="Voltage V (Volts)", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "social-l3-needs-wants-economics":
            weekly = st.slider("Weekly Savings (PKR)", 50, 1000, 150, 50, key=f"vis_{lid}_wk")
            weeks = list(range(1, 13))
            totals = [weekly * w for w in weeks]
            st.caption(f"Saving {weekly} PKR/week builds **{weekly * 12} PKR** in 12 weeks.")
            fig = go.Figure(data=[go.Bar(x=[f"W{w}" for w in weeks], y=totals, marker_color="#0F766E")])
            fig.update_layout(height=250, yaxis_title="Cumulative Savings (PKR)", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "gk-l1-solar-system":
            planets = ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]
            diam_km = [4879, 12104, 12742, 6779, 139820, 116460, 50724, 49244]
            fig = go.Figure(data=[go.Bar(x=planets, y=diam_km, marker_color=["#94A3B8", "#D97706", "#0284C7", "#DC2626", "#F59E0B", "#EAB308", "#06B6D4", "#1D4ED8"])])
            fig.update_layout(height=260, yaxis_title="Diameter (km)", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

        elif lid == "gk-l2-world-continents":
            fig = go.Figure(
                data=[
                    go.Pie(
                        labels=["Oceans & Water (71%)", "Continents & Land (29%)"],
                        values=[71, 29],
                        marker_colors=["#0284C7", "#0F766E"],
                        hole=0.35,
                    )
                ]
            )
            fig.update_layout(height=260, margin=dict(l=20, r=20, t=20, b=20))
            st.plotly_chart(fig, use_container_width=True)

        else:
            # Generic interactive linear graph for additional Math / Physics lessons
            c1, c2 = st.columns(2)
            m_val = c1.slider("Slope (m)", -5.0, 5.0, 2.0, 0.5, key=f"vis_{lid}_m")
            b_val = c2.slider("Intercept (b)", -10.0, 10.0, 1.0, 1.0, key=f"vis_{lid}_b")
            xs = list(range(-8, 9))
            ys = [m_val * x + b_val for x in xs]
            fig = go.Figure(data=[go.Scatter(x=xs, y=ys, mode="lines+markers", line=dict(color="#0F766E", width=3))])
            fig.update_layout(height=250, xaxis_title="x", yaxis_title="y = mx + b", margin=dict(l=20, r=20, t=20, b=25))
            st.plotly_chart(fig, use_container_width=True)

    return True
