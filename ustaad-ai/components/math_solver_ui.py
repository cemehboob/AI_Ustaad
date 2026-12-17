"""Mathematics Question Solver & Interactive Simulation UI (Mathematics section only).

Zero AI tokens used on solving or interactive simulation slider updates.
"""

from __future__ import annotations

import hashlib
import math

import plotly.graph_objects as go
import streamlit as st

from models.schemas import Locale
from services.math_ocr import extract_math_from_image
from services.math_solver import MathSolution, solve_math_question

QUICK_EXAMPLES: list[str] = [
    "Solve 2x + 4 = 12",
    "Calculate 25% of 200",
    "Find the area of a rectangle with length 8 cm and width 5 cm",
    "Calculate 1/2 + 1/4",
    "Solve x² - 5x + 6 = 0",
    "Find the value of sin 30°",
    "Draw the graph of y = 2x + 1",
    "8 + 5",
]

MATH_SYMBOLS: list[str] = ["²", "³", "√", "÷", "×", "π", "°", "=", "+", "-", "(", ")"]


def _append_symbol(symbol: str, state_key: str) -> None:
    st.session_state[state_key] = st.session_state.get(state_key, "") + symbol


def _set_example(example_text: str, state_key: str) -> None:
    st.session_state[state_key] = example_text


def _render_simulation(sol: MathSolution, key_prefix: str) -> None:
    st.markdown("#### Interactive Simulation")

    if sol.category == "linear":
        c1, c2, c3 = st.columns(3)
        a = c1.slider("a (slope)", -10.0, 10.0, float(sol.sim_params.get("a", 2.0)), 0.5, key=f"{key_prefix}_lin_a")
        b = c2.slider("b (offset)", -20.0, 20.0, float(sol.sim_params.get("b", 4.0)), 1.0, key=f"{key_prefix}_lin_b")
        c = c3.slider("c (target)", -20.0, 30.0, float(sol.sim_params.get("c", 12.0)), 1.0, key=f"{key_prefix}_lin_c")
        x_sol = (c - b) / a if a != 0 else 0.0
        xs = [x_sol - 8 + i * 0.5 for i in range(33)]
        ys = [a * x + b for x in xs]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name=f"y = {a}x + {b}", line=dict(color="#0F766E", width=3)))
        fig.add_trace(go.Scatter(x=xs, y=[c] * len(xs), mode="lines", name=f"y = {c}", line=dict(color="#D97706", dash="dash")))
        if a != 0:
            fig.add_trace(go.Scatter(x=[x_sol], y=[c], mode="markers+text", name="Solution", text=[f"x = {x_sol:.2f}"], textposition="top center", marker=dict(size=12, color="#DC2626")))
        fig.update_layout(height=300, margin=dict(l=20, r=20, t=25, b=30))
        st.plotly_chart(fig, use_container_width=True)

    elif sol.category == "quadratic":
        c1, c2, c3 = st.columns(3)
        a = c1.slider("a", -5.0, 5.0, float(sol.sim_params.get("a", 1.0)), 0.5, key=f"{key_prefix}_q_a")
        b = c2.slider("b", -10.0, 10.0, float(sol.sim_params.get("b", -5.0)), 0.5, key=f"{key_prefix}_q_b")
        c = c3.slider("c", -10.0, 10.0, float(sol.sim_params.get("c", 6.0)), 0.5, key=f"{key_prefix}_q_c")
        xs = [-6 + i * 0.25 for i in range(65)]
        ys = [a * x * x + b * x + c for x in xs]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="f(x)", line=dict(color="#0F766E", width=3)))
        fig.add_hline(y=0, line_dash="dot", line_color="#64748B")
        if a != 0 and (b * b - 4 * a * c) >= 0:
            disc = b * b - 4 * a * c
            r1 = (-b + math.sqrt(disc)) / (2 * a)
            r2 = (-b - math.sqrt(disc)) / (2 * a)
            fig.add_trace(go.Scatter(x=[r1, r2], y=[0, 0], mode="markers", name="Real Roots", marker=dict(size=11, color="#DC2626")))
        fig.update_layout(height=300, margin=dict(l=20, r=20, t=25, b=30))
        st.plotly_chart(fig, use_container_width=True)

    elif sol.category == "percentage":
        c1, c2 = st.columns(2)
        pct = c1.slider("Percentage (%)", 0.0, 100.0, min(100.0, max(0.0, float(sol.sim_params.get("percent", 25.0)))), 1.0, key=f"{key_prefix}_pct")
        base = c2.slider("Base Amount", 10.0, 5000.0, min(5000.0, max(10.0, float(sol.sim_params.get("base", 200.0)))), 10.0, key=f"{key_prefix}_base")
        part = (pct / 100.0) * base
        rem = max(0.0, base - part)
        fig = go.Figure(data=[go.Bar(x=[f"{pct:.0f}% Part", "Remaining"], y=[part, rem], marker_color=["#D97706", "#0F766E"], text=[f"{part:.1f}", f"{rem:.1f}"], textposition="auto")])
        fig.update_layout(height=270, margin=dict(l=20, r=20, t=25, b=30))
        st.plotly_chart(fig, use_container_width=True)

    elif sol.category == "geometry":
        c1, c2 = st.columns(2)
        length = c1.slider("Length", 1.0, 20.0, min(20.0, max(1.0, float(sol.sim_params.get("length", 8.0)))), 0.5, key=f"{key_prefix}_len")
        width = c2.slider("Width", 1.0, 20.0, min(20.0, max(1.0, float(sol.sim_params.get("width", 5.0)))), 0.5, key=f"{key_prefix}_wid")
        st.caption(f"Live Area = **{length * width:.2f}** sq units • Perimeter = **{2 * (length + width):.2f}** units")
        fig = go.Figure()
        fig.add_shape(type="rect", x0=0, y0=0, x1=length, y1=width, fillcolor="rgba(15, 118, 110, 0.25)", line=dict(color="#0F766E", width=3))
        fig.update_xaxes(range=[-1, max(10, length + 2)])
        fig.update_yaxes(range=[-1, max(10, width + 2)], scaleanchor="x", scaleratio=1)
        fig.update_layout(height=280, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig, use_container_width=True)

    elif sol.category == "trig":
        deg = st.slider("Angle (degrees)", 0, 360, int(round(float(sol.sim_params.get("degrees", 30.0)))) % 360, 5, key=f"{key_prefix}_deg")
        rad = math.radians(deg)
        st.caption(f"sin({deg}°) = **{math.sin(rad):.4f}** • cos({deg}°) = **{math.cos(rad):.4f}**")
        theta = [math.radians(t) for t in range(361)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=[math.cos(t) for t in theta], y=[math.sin(t) for t in theta], mode="lines", name="Unit Circle", line=dict(color="#94A3B8")))
        fig.add_trace(go.Scatter(x=[0, math.cos(rad)], y=[0, math.sin(rad)], mode="lines+markers", name=f"{deg}°", line=dict(color="#D97706", width=3), marker=dict(size=10)))
        fig.update_yaxes(scaleanchor="x", scaleratio=1)
        fig.update_layout(height=280, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig, use_container_width=True)

    elif sol.category == "graph":
        c1, c2 = st.columns(2)
        m_val = c1.slider("Slope (m)", -10.0, 10.0, float(sol.sim_params.get("m", 2.0)), 0.5, key=f"{key_prefix}_gm")
        b_val = c2.slider("y-intercept (b)", -10.0, 10.0, float(sol.sim_params.get("b", 1.0)), 0.5, key=f"{key_prefix}_gb")
        xs = list(range(-10, 11))
        ys = [m_val * x + b_val for x in xs]
        fig = go.Figure(data=[go.Scatter(x=xs, y=ys, mode="lines+markers", name=f"y = {m_val}x + {b_val}", line=dict(color="#0F766E", width=3))])
        fig.add_hline(y=0, line_dash="dot", line_color="#94A3B8")
        fig.add_vline(x=0, line_dash="dot", line_color="#94A3B8")
        fig.update_layout(height=290, margin=dict(l=20, r=20, t=25, b=25))
        st.plotly_chart(fig, use_container_width=True)

    elif sol.category == "fraction":
        c1, c2, c3, c4 = st.columns(4)
        n1 = c1.slider("Numerator 1", 0, 12, min(12, max(0, int(sol.sim_params.get("n1", 1)))), key=f"{key_prefix}_fn1")
        d1 = c2.slider("Denominator 1", 1, 12, min(12, max(1, int(sol.sim_params.get("d1", 2)))), key=f"{key_prefix}_fd1")
        n2 = c3.slider("Numerator 2", 0, 12, min(12, max(0, int(sol.sim_params.get("n2", 1)))), key=f"{key_prefix}_fn2")
        d2 = c4.slider("Denominator 2", 1, 12, min(12, max(1, int(sol.sim_params.get("d2", 4)))), key=f"{key_prefix}_fd2")
        op = str(sol.sim_params.get("op", "+"))
        v1 = n1 / d1
        v2 = n2 / d2
        combined = v1 + v2 if op == "+" else (v1 - v2 if op == "-" else (v1 * v2 if op == "*" else (v1 / v2 if v2 != 0 else 0.0)))
        fig = go.Figure(
            data=[
                go.Bar(
                    x=[f"First ({n1}/{d1})", f"Second ({n2}/{d2})", f"Result ({op})"],
                    y=[v1, v2, combined],
                    marker_color=["#0F766E", "#0284C7", "#D97706"],
                    text=[f"{v1:.3f}", f"{v2:.3f}", f"{combined:.3f}"],
                    textposition="auto",
                )
            ]
        )
        fig.update_layout(height=270, yaxis_title="Decimal Value", margin=dict(l=20, r=20, t=20, b=25))
        st.plotly_chart(fig, use_container_width=True)

    elif sol.category == "arithmetic":
        val = float(sol.sim_params.get("value", 0.0))
        scale = st.slider("Explore Multiplier", 1, 10, 1, key=f"{key_prefix}_arith_mult")
        fig = go.Figure(
            data=[
                go.Bar(
                    x=["Base Result", f"Result × {scale}"],
                    y=[val, val * scale],
                    marker_color=["#0F766E", "#D97706"],
                    text=[f"{val:.4g}", f"{val * scale:.4g}"],
                    textposition="auto",
                )
            ]
        )
        fig.update_layout(height=250, margin=dict(l=20, r=20, t=20, b=25))
        st.plotly_chart(fig, use_container_width=True)


def render_math_solver_section(locale: Locale, *, key_prefix: str = "math_solver") -> None:
    """Render the Mathematics Question Solver & Interactive Simulation card (Math section only)."""
    input_key = f"{key_prefix}_question_input"
    mode_key = f"{key_prefix}_mode"
    result_key = f"{key_prefix}_result"

    if input_key not in st.session_state:
        st.session_state[input_key] = ""
    if mode_key not in st.session_state:
        st.session_state[mode_key] = "manual"

    badge = (
        "🧮 اضافی ریاضی سہولت (اسباق سے آزاد)"
        if locale == Locale.UR
        else "🧮 ADDITIONAL MATHEMATICS CAPABILITY (INDEPENDENT OF LESSONS)"
    )
    title = (
        "ریاضی سوال حل کنندہ اور انٹرایکٹو سیمولیشن"
        if locale == Locale.UR
        else "Mathematics Question Solver & Interactive Simulation"
    )
    subtitle = (
        "کوئی بھی ریاضی سوال لکھیں، اپ لوڈ کریں یا اسکین کریں ← درستگی کی تصدیق ← مرحلہ وار حل ← انٹرایکٹو سیمولیشن۔"
        if locale == Locale.UR
        else "Enter, upload, or scan any math question → independently validate accuracy → view step-by-step solution → explore an interactive simulation."
    )

    with st.container(border=True):
        st.markdown(
            f'<div style="color:#B45309;font-size:0.78rem;font-weight:700;letter-spacing:0.03em;">{badge}</div>'
            f'<h3 style="margin:0.2rem 0 0.25rem 0;">{title}</h3>'
            f'<p style="margin:0 0 0.75rem 0;opacity:0.85;font-size:0.93rem;">{subtitle}</p>',
            unsafe_allow_html=True,
        )

        # 3 input mode buttons matching the reference UI
        m1, m2, m3 = st.columns(3)
        if m1.button(
            "Enter Question Manually",
            key=f"{key_prefix}_btn_manual",
            type="primary" if st.session_state[mode_key] == "manual" else "secondary",
            icon=":material/calculate:",
            use_container_width=True,
        ):
            st.session_state[mode_key] = "manual"
            st.rerun()
        if m2.button(
            "Upload Question (PDF / Image)",
            key=f"{key_prefix}_btn_upload",
            type="primary" if st.session_state[mode_key] == "upload" else "secondary",
            icon=":material/upload_file:",
            use_container_width=True,
        ):
            st.session_state[mode_key] = "upload"
            st.rerun()
        if m3.button(
            "Scan Question Using Camera",
            key=f"{key_prefix}_btn_camera",
            type="primary" if st.session_state[mode_key] == "camera" else "secondary",
            icon=":material/photo_camera:",
            use_container_width=True,
        ):
            st.session_state[mode_key] = "camera"
            st.rerun()

        mode = st.session_state[mode_key]

        if mode == "upload":
            uploaded = st.file_uploader(
                "Upload a photo or PDF of your math question",
                type=["png", "jpg", "jpeg", "pdf"],
                key=f"{key_prefix}_uploader",
            )
            if uploaded is not None:
                raw_bytes = uploaded.getvalue()
                file_sig = hashlib.sha256(raw_bytes).hexdigest()[:16]
                last_sig_key = f"{key_prefix}_last_ocr_sig"
                ocr_msg_key = f"{key_prefix}_ocr_msg"

                if uploaded.type.startswith("image/"):
                    st.image(uploaded, caption="Uploaded math question (kept in session only)", width=360)
                    # Automatically extract math once when a new image is uploaded
                    if st.session_state.get(last_sig_key) != file_sig:
                        with st.spinner("Reading math question from image..."):
                            ocr = extract_math_from_image(
                                raw_bytes,
                                mime_type=uploaded.type,
                                preferred_vision_model=st.session_state.get("admin_vision_model"),
                            )
                        st.session_state[last_sig_key] = file_sig
                        st.session_state[ocr_msg_key] = ocr
                        if ocr.ok and ocr.extracted_text:
                            st.session_state[input_key] = ocr.extracted_text
                            st.session_state[result_key] = solve_math_question(ocr.extracted_text)

                    ocr_res = st.session_state.get(ocr_msg_key)
                    if ocr_res is not None:
                        if ocr_res.ok:
                            st.success(f"Read from image: `{ocr_res.extracted_text}`")
                        else:
                            st.warning(ocr_res.message)

                    if st.button(
                        "Re-read Image",
                        key=f"{key_prefix}_reread_img",
                        icon=":material/document_scanner:",
                    ):
                        with st.spinner("Reading math question from image..."):
                            ocr = extract_math_from_image(
                                raw_bytes,
                                mime_type=uploaded.type,
                                preferred_vision_model=st.session_state.get("admin_vision_model"),
                            )
                        st.session_state[ocr_msg_key] = ocr
                        if ocr.ok and ocr.extracted_text:
                            st.session_state[input_key] = ocr.extracted_text
                            st.session_state[result_key] = solve_math_question(ocr.extracted_text)
                        st.rerun()
                else:
                    st.info(f"Uploaded PDF: `{uploaded.name}` — type or paste the math expression below to solve it.")

        elif mode == "camera":
            st.caption("Privacy notice: Camera snapshots stay in your current session only and are never saved to any database.")
            cam_photo = st.camera_input("Scan your math question", key=f"{key_prefix}_cam")
            if cam_photo is not None:
                cam_bytes = cam_photo.getvalue()
                cam_sig = hashlib.sha256(cam_bytes).hexdigest()[:16]
                last_cam_key = f"{key_prefix}_last_cam_sig"
                cam_ocr_key = f"{key_prefix}_cam_ocr_msg"
                if st.session_state.get(last_cam_key) != cam_sig:
                    with st.spinner("Reading math question from camera scan..."):
                        ocr = extract_math_from_image(cam_bytes, mime_type="image/jpeg")
                    st.session_state[last_cam_key] = cam_sig
                    st.session_state[cam_ocr_key] = ocr
                    if ocr.ok and ocr.extracted_text:
                        st.session_state[input_key] = ocr.extracted_text
                        st.session_state[result_key] = solve_math_question(ocr.extracted_text)
                cam_res = st.session_state.get(cam_ocr_key)
                if cam_res is not None:
                    if cam_res.ok:
                        st.success(f"Read from camera scan: `{cam_res.extracted_text}`")
                    else:
                        st.warning(cam_res.message)

        # Symbol toolbar
        st.markdown("**Enter or Paste Mathematical Question**")
        sym_cols = st.columns(len(MATH_SYMBOLS))
        for idx, sym in enumerate(MATH_SYMBOLS):
            sym_cols[idx].button(
                sym,
                key=f"{key_prefix}_sym_{idx}",
                on_click=_append_symbol,
                args=(sym, input_key),
                use_container_width=True,
            )

        st.text_area(
            "Math Question",
            key=input_key,
            placeholder="Example: Solve 2x + 4 = 12 | Calculate 25% of 200 | Find the area of a rectangle with length 8 cm and width 5 cm",
            height=90,
            label_visibility="collapsed",
        )

        # Quick Examples chips (2 rows of 4)
        st.caption("**Quick Examples:**")
        row1 = st.columns(4)
        for idx, ex in enumerate(QUICK_EXAMPLES[:4]):
            row1[idx].button(
                ex,
                key=f"{key_prefix}_ex_{idx}",
                on_click=_set_example,
                args=(ex, input_key),
                use_container_width=True,
            )
        row2 = st.columns(4)
        for idx, ex in enumerate(QUICK_EXAMPLES[4:]):
            row2[idx].button(
                ex,
                key=f"{key_prefix}_ex_{idx + 4}",
                on_click=_set_example,
                args=(ex, input_key),
                use_container_width=True,
            )

        _, btn_col = st.columns([2, 1])
        if btn_col.button(
            "Validate & Solve Question",
            key=f"{key_prefix}_solve_btn",
            type="primary",
            icon=":material/auto_awesome:",
            use_container_width=True,
        ):
            st.session_state[result_key] = solve_math_question(st.session_state[input_key])

        sol: MathSolution | None = st.session_state.get(result_key)
        if sol is not None:
            st.divider()
            if not sol.ok:
                st.warning(sol.validation_note)
            else:
                st.success(f"**Verified Answer:** `{sol.answer_display}`")
                st.caption(sol.validation_note)
                st.markdown("**Step-by-Step Solution:**")
                for i, step in enumerate(sol.steps, start=1):
                    st.markdown(f"{i}. {step}")
                _render_simulation(sol, key_prefix=key_prefix)
