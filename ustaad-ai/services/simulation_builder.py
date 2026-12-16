"""Deterministic 6-scene Educational Simulation builder (0 AI tokens, EN/UR RTL).

Builds a self-contained HTML5/CSS3/JS interactive animated simulation player from any
saved Ustaad AI lesson (Mathematics, English, or Urdu).
"""

from __future__ import annotations

import html
import json
from dataclasses import asdict, dataclass

from models.schemas import Lesson, Locale


@dataclass(frozen=True)
class SimulationScene:
    step: int
    total: int
    tag: str
    title: str
    body: str
    subtitle: str
    badge: str
    narration: str


def build_lesson_scenes(
    lesson: Lesson,
    locale: Locale,
    style: str = "process_flow",
) -> list[SimulationScene]:
    """Deterministically transform a bilingual Lesson into 6 animated scenes."""
    is_ur = locale == Locale.UR
    title = lesson.title.get(locale)
    objective = lesson.objective.get(locale)
    summary = lesson.summary.get(locale)
    explanations = [p.get(locale) for p in lesson.explanation]
    we = lesson.worked_example
    we_problem = we.problem.get(locale)
    we_steps = [s.get(locale) for s in we.steps]
    we_solution = we.solution.get(locale)
    takeaways = [t.get(locale) for t in lesson.key_takeaways]

    expl_1 = explanations[0] if len(explanations) > 0 else summary
    expl_2 = (
        " ".join(explanations[1:])
        if len(explanations) > 1
        else (explanations[0] if explanations else summary)
    )
    steps_joined = " ".join(f"({i + 1}) {st}" for i, st in enumerate(we_steps))
    takeaways_joined = " • ".join(takeaways) if takeaways else objective

    style_tag = {
        "process_flow": ("PROCESS FLOW" if not is_ur else "مرحلہ وار بہاؤ"),
        "worked_walkthrough": ("WORKED WALKTHROUGH" if not is_ur else "حل شدہ مثال"),
        "concept_cards": ("CONCEPT CARDS" if not is_ur else "بنیادی تصورات"),
    }.get(style, "SIMULATION")

    if is_ur:
        raw_scenes = [
            (
                f"بنیادی تصور اور مقصد • {style_tag}",
                f"بنیادی تصور: {title}",
                f"{objective} {summary}",
                lesson.subject_slug.upper(),
            ),
            (
                "تفصیلی وضاحت • حصہ 1",
                f"اہم اصول سمجھیں: {title}",
                expl_1,
                "بنیادی اصول",
            ),
            (
                "عملی اطلاق • حصہ 2",
                "روزمرہ زندگی میں استعمال",
                expl_2,
                "عملی مثال",
            ),
            (
                "حل شدہ مثال • سوال",
                "آئیے ایک مثال حل کریں",
                we_problem,
                "سوال",
            ),
            (
                "مرحلہ وار حل",
                f"جواب: {we_solution}",
                steps_joined or we_solution,
                "مکمل حل",
            ),
            (
                "اہم نکات اور اگلا قدم",
                "یاد رکھنے کے اہم نکات",
                takeaways_joined,
                "مشق کے لیے تیار",
            ),
        ]
    else:
        raw_scenes = [
            (
                f"CORE CONCEPT & OVERVIEW • {style_tag}",
                f"Core Concept: {title}",
                f"{objective} {summary}",
                lesson.subject_slug.title(),
            ),
            (
                "DETAILED EXPLANATION • PART 1",
                f"Understanding {title}",
                expl_1,
                "Foundation",
            ),
            (
                "EVERYDAY CONTEXT • PART 2",
                "How It Works in Daily Life",
                expl_2,
                "Real-World Use",
            ),
            (
                "WORKED EXAMPLE • PROBLEM",
                "Let's Walk Through an Example",
                we_problem,
                "Worked Example",
            ),
            (
                "STEP-BY-STEP SOLUTION",
                f"Solution: {we_solution}",
                steps_joined or we_solution,
                "Verified Steps",
            ),
            (
                "KEY TAKEAWAYS & PRACTICE",
                "Remember These Key Points",
                takeaways_joined,
                "Ready for Practice",
            ),
        ]

    total = len(raw_scenes)
    scenes: list[SimulationScene] = []
    for idx, (tag, s_title, body, badge) in enumerate(raw_scenes, start=1):
        narration = (
            f"مرحلہ {idx} از {total}: {s_title}۔ {body}"
            if is_ur
            else f"Step {idx} of {total}: {s_title}. {body}"
        )
        scenes.append(
            SimulationScene(
                step=idx,
                total=total,
                tag=tag,
                title=s_title,
                body=body,
                subtitle=body,
                badge=badge,
                narration=narration,
            )
        )
    return scenes


def detect_visual_simulation_type(lesson: Lesson) -> str:
    """Check if a real animated visual/diagrammatic simulation can be built for this lesson.

    Returns a visual simulation key (e.g. 'photosynthesis', 'water_cycle', 'circuit')
    or 'text' ONLY when no graphical/diagrammatic simulation applies.
    """
    lid = lesson.id.lower()
    haystack = f"{lid} {lesson.title.en.lower()} {lesson.topic_slug.lower()}"

    if "photosynthesis" in haystack or "plant" in haystack:
        return "photosynthesis"
    if "water-cycle" in haystack or "water cycle" in haystack or "evaporation" in haystack:
        return "water_cycle"
    if "states-of-matter" in haystack or "solid" in haystack and "liquid" in haystack:
        return "states_of_matter"
    if "cell" in haystack:
        return "cell"
    if "human-body" in haystack or "heart" in haystack or "respiratory" in haystack or "circulatory" in haystack:
        return "heart_lungs"
    if "circuit" in haystack or "electricity" in haystack or "ohm" in haystack:
        return "circuit"
    if "forces" in haystack or "gravity" in haystack or "friction" in haystack or "motion" in haystack:
        return "forces_motion"
    if "light" in haystack or "sound" in haystack or "mirror" in haystack or "wave" in haystack:
        return "light_sound"
    if "solar" in haystack or "planet" in haystack:
        return "solar_system"
    if "fraction" in haystack:
        return "fractions"
    if "place-value" in haystack or "place value" in haystack:
        return "place_value"
    return "text"


def _build_visual_svg(sim_type: str, is_ur: bool) -> str:
    """Return an animated, bilingual SVG diagram for the detected simulation type."""
    if sim_type == "photosynthesis":
        l_sun = "سورج کی روشنی" if is_ur else "Sunlight"
        l_co2 = "کاربن ڈائی آکسائیڈ" if is_ur else "Carbon Dioxide (CO₂)"
        l_h2o = "پانی" if is_ur else "Water (H₂O)"
        l_o2 = "آکسیجن" if is_ur else "Oxygen (O₂)"
        l_sug = "گلوکوز / خوراک" if is_ur else "Sugars (Glucose)"
        l_ttl = "ضیائی تالیف کا عمل" if is_ur else "Process of Photosynthesis"
        return f"""
        <svg viewBox="0 0 760 270" class="sim-svg" aria-label="{l_ttl}">
          <defs>
            <linearGradient id="skyGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#0EA5E9" stop-opacity="0.32"/>
              <stop offset="100%" stop-color="#0C4A6E" stop-opacity="0.10"/>
            </linearGradient>
            <radialGradient id="sunGrad" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stop-color="#FEF08A"/>
              <stop offset="65%" stop-color="#F59E0B"/>
              <stop offset="100%" stop-color="#EA580C" stop-opacity="0.2"/>
            </radialGradient>
          </defs>
          <rect x="0" y="0" width="760" height="210" rx="10" fill="url(#skyGrad)"/>
          <rect x="0" y="210" width="760" height="60" rx="6" fill="#5C3A21"/>
          <line x1="0" y1="210" x2="760" y2="210" stroke="#92400E" stroke-width="3"/>

          <!-- Animated Sun -->
          <g class="vis-part" data-steps="1,2,6">
            <circle cx="95" cy="58" r="34" fill="url(#sunGrad)" class="pulse-slow"/>
            <line x1="130" y1="78" x2="295" y2="122" stroke="#FACC15" stroke-width="3" stroke-dasharray="8 6" class="flow-dash"/>
            <polygon points="295,122 282,113 285,126" fill="#FACC15"/>
            <text x="95" y="108" text-anchor="middle" fill="#FEF08A" font-size="13" font-weight="700" class="svg-label">{l_sun}</text>
          </g>

          <!-- Animated CO2 input -->
          <g class="vis-part" data-steps="1,3,4,6">
            <circle cx="80" cy="148" r="10" fill="#EF4444"/><circle cx="96" cy="148" r="11" fill="#475569"/><circle cx="112" cy="148" r="10" fill="#EF4444"/>
            <line x1="132" y1="148" x2="295" y2="148" stroke="#38BDF8" stroke-width="3" stroke-dasharray="6 5" class="flow-dash"/>
            <polygon points="295,148 283,142 283,154" fill="#38BDF8"/>
            <text x="96" y="176" text-anchor="middle" fill="#BAE6FD" font-size="12.5" font-weight="700" class="svg-label">{l_co2}</text>
          </g>

          <!-- Animated Water from soil to roots -->
          <g class="vis-part" data-steps="1,3,4,6">
            <ellipse cx="180" cy="222" rx="46" ry="12" fill="#0284C7" opacity="0.75"/>
            <path d="M225,224 Q295,232 355,228" fill="none" stroke="#38BDF8" stroke-width="3" stroke-dasharray="6 5" class="flow-dash"/>
            <polygon points="355,228 344,222 344,234" fill="#38BDF8"/>
            <text x="180" y="254" text-anchor="middle" fill="#7DD3FC" font-size="12.5" font-weight="700" class="svg-label">{l_h2o}</text>
          </g>

          <!-- Sunflower / Green Plant -->
          <g class="vis-part" data-steps="1,2,3,4,5,6">
            <!-- Roots -->
            <path d="M380,210 C372,226 356,238 345,252 M380,210 C380,230 378,246 375,260 M380,210 C392,226 406,240 418,252" stroke="#D6B28D" stroke-width="3" fill="none"/>
            <!-- Stem -->
            <rect x="375" y="96" width="10" height="114" rx="4" fill="#16A34A"/>
            <!-- Leaves -->
            <ellipse cx="336" cy="145" rx="42" ry="16" transform="rotate(-18 336 145)" fill="#22C55E" stroke="#15803D" stroke-width="2"/>
            <ellipse cx="424" cy="145" rx="42" ry="16" transform="rotate(18 424 145)" fill="#22C55E" stroke="#15803D" stroke-width="2"/>
            <ellipse cx="344" cy="182" rx="34" ry="13" transform="rotate(-12 344 182)" fill="#16A34A"/>
            <ellipse cx="416" cy="182" rx="34" ry="13" transform="rotate(12 416 182)" fill="#16A34A"/>
            <!-- Flower -->
            <circle cx="380" cy="72" r="28" fill="#FACC15" stroke="#EA580C" stroke-width="3" stroke-dasharray="6 4"/>
            <circle cx="380" cy="72" r="15" fill="#78350F"/>
          </g>

          <!-- Animated Oxygen output -->
          <g class="vis-part" data-steps="1,5,6">
            <line x1="466" y1="128" x2="600" y2="82" stroke="#34D399" stroke-width="3" stroke-dasharray="6 5" class="flow-dash"/>
            <polygon points="600,82 586,80 591,92" fill="#34D399"/>
            <circle cx="634" cy="72" r="11" fill="#34D399"/><circle cx="654" cy="72" r="11" fill="#10B981"/>
            <text x="644" y="102" text-anchor="middle" fill="#6EE7B7" font-size="13" font-weight="700" class="svg-label">{l_o2}</text>
          </g>

          <!-- Animated Sugars / Glucose output -->
          <g class="vis-part" data-steps="1,4,5,6">
            <line x1="466" y1="158" x2="598" y2="174" stroke="#FBBF24" stroke-width="3" stroke-dasharray="6 5" class="flow-dash"/>
            <polygon points="598,174 587,166 585,178" fill="#FBBF24"/>
            <rect x="615" y="156" width="24" height="24" rx="4" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="2"/>
            <rect x="644" y="162" width="24" height="24" rx="4" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="2"/>
            <text x="642" y="203" text-anchor="middle" fill="#FDE68A" font-size="13" font-weight="700" class="svg-label">{l_sug}</text>
          </g>
        </svg>
        """

    if sim_type == "water_cycle":
        l_evap = "تبخیر (Evaporation)" if is_ur else "Evaporation"
        l_cond = "تکثیف (Condensation)" if is_ur else "Condensation"
        l_prec = "بارش (Precipitation)" if is_ur else "Precipitation"
        return f"""
        <svg viewBox="0 0 760 260" class="sim-svg" aria-label="Water Cycle">
          <rect x="0" y="0" width="760" height="205" rx="10" fill="#0C4A6E" opacity="0.28"/>
          <rect x="0" y="205" width="760" height="55" rx="6" fill="#0284C7"/>
          <circle cx="100" cy="54" r="30" fill="#F59E0B" class="pulse-slow"/>
          <!-- Evaporation -->
          <g class="vis-part" data-steps="1,2,6">
            <path d="M180,200 Q165,155 180,115 M225,200 Q210,155 225,115" fill="none" stroke="#38BDF8" stroke-width="3" stroke-dasharray="6 5" class="flow-dash"/>
            <text x="200" y="165" text-anchor="middle" fill="#BAE6FD" font-size="13" font-weight="700" class="svg-label">{l_evap}</text>
          </g>
          <!-- Clouds / Condensation -->
          <g class="vis-part" data-steps="1,3,6">
            <circle cx="380" cy="68" r="28" fill="#E2E8F0"/><circle cx="415" cy="58" r="34" fill="#F8FAFC"/><circle cx="455" cy="68" r="26" fill="#E2E8F0"/>
            <text x="418" y="114" text-anchor="middle" fill="#F8FAFC" font-size="13" font-weight="700" class="svg-label">{l_cond}</text>
          </g>
          <!-- Rain / Precipitation -->
          <g class="vis-part" data-steps="1,4,5,6">
            <line x1="560" y1="100" x2="550" y2="188" stroke="#38BDF8" stroke-width="3" stroke-dasharray="7 6" class="flow-dash"/>
            <line x1="600" y1="100" x2="590" y2="188" stroke="#38BDF8" stroke-width="3" stroke-dasharray="7 6" class="flow-dash"/>
            <line x1="640" y1="100" x2="630" y2="188" stroke="#38BDF8" stroke-width="3" stroke-dasharray="7 6" class="flow-dash"/>
            <text x="600" y="75" text-anchor="middle" fill="#7DD3FC" font-size="13" font-weight="700" class="svg-label">{l_prec}</text>
          </g>
        </svg>
        """

    if sim_type == "states_of_matter":
        return """
        <svg viewBox="0 0 760 250" class="sim-svg" aria-label="States of Matter">
          <g class="vis-part" data-steps="1,2,6">
            <rect x="40" y="45" width="190" height="150" rx="12" fill="#1E293B" stroke="#38BDF8" stroke-width="2"/>
            <text x="135" y="222" text-anchor="middle" fill="#7DD3FC" font-size="14" font-weight="700" class="svg-label">Solid / ٹھوس</text>
            <circle cx="95" cy="95" r="14" fill="#38BDF8"/><circle cx="135" cy="95" r="14" fill="#38BDF8"/><circle cx="175" cy="95" r="14" fill="#38BDF8"/>
            <circle cx="95" cy="135" r="14" fill="#38BDF8"/><circle cx="135" cy="135" r="14" fill="#38BDF8"/><circle cx="175" cy="135" r="14" fill="#38BDF8"/>
          </g>
          <g class="vis-part" data-steps="1,3,4,6">
            <rect x="285" y="45" width="190" height="150" rx="12" fill="#1E293B" stroke="#14B8A6" stroke-width="2"/>
            <text x="380" y="222" text-anchor="middle" fill="#5EEAD4" font-size="14" font-weight="700" class="svg-label">Liquid / مائع</text>
            <circle cx="330" cy="130" r="14" fill="#14B8A6" class="pulse-slow"/><circle cx="375" cy="150" r="14" fill="#14B8A6"/>
            <circle cx="425" cy="136" r="14" fill="#14B8A6" class="pulse-slow"/><circle cx="355" cy="108" r="14" fill="#14B8A6"/>
            <circle cx="410" cy="102" r="14" fill="#14B8A6"/>
          </g>
          <g class="vis-part" data-steps="1,4,5,6">
            <rect x="530" y="45" width="190" height="150" rx="12" fill="#1E293B" stroke="#FACC15" stroke-width="2"/>
            <text x="625" y="222" text-anchor="middle" fill="#FDE047" font-size="14" font-weight="700" class="svg-label">Gas / گیس</text>
            <circle cx="570" cy="80" r="12" fill="#FACC15" class="pulse-slow"/><circle cx="675" cy="75" r="12" fill="#FACC15"/>
            <circle cx="625" cy="125" r="12" fill="#FACC15" class="pulse-slow"/><circle cx="575" cy="165" r="12" fill="#FACC15"/>
            <circle cx="685" cy="160" r="12" fill="#FACC15" class="pulse-slow"/>
          </g>
        </svg>
        """

    if sim_type == "cell":
        return """
        <svg viewBox="0 0 760 250" class="sim-svg" aria-label="Plant Cell Diagram">
          <rect x="190" y="25" width="380" height="200" rx="28" fill="#14532D" stroke="#22C55E" stroke-width="6"/>
          <rect x="206" y="40" width="348" height="170" rx="20" fill="#166534" stroke="#86EFAC" stroke-width="2" stroke-dasharray="6 4"/>
          <circle cx="320" cy="122" r="38" fill="#7C3AED" stroke="#C4B5FD" stroke-width="3" class="pulse-slow"/>
          <ellipse cx="465" cy="92" rx="34" ry="16" fill="#22C55E" stroke="#BBF7D0" stroke-width="2"/>
          <ellipse cx="465" cy="155" rx="34" ry="16" fill="#22C55E" stroke="#BBF7D0" stroke-width="2"/>
          <text x="320" y="126" text-anchor="middle" fill="#FFFFFF" font-size="13" font-weight="700" class="svg-label">Nucleus</text>
          <text x="465" y="96" text-anchor="middle" fill="#052E16" font-size="11" font-weight="700" class="svg-label">Chloroplast</text>
          <text x="95" y="65" fill="#86EFAC" font-size="13" font-weight="700" class="svg-label">Cell Wall →</text>
          <text x="600" y="195" fill="#BAE6FD" font-size="13" font-weight="700" class="svg-label">← Cytoplasm</text>
        </svg>
        """

    if sim_type == "circuit":
        return """
        <svg viewBox="0 0 760 250" class="sim-svg" aria-label="Electric Circuit">
          <rect x="150" y="50" width="460" height="150" rx="18" fill="none" stroke="#F59E0B" stroke-width="5" stroke-dasharray="10 6" class="flow-dash"/>
          <rect x="120" y="95" width="60" height="60" rx="8" fill="#1E293B" stroke="#38BDF8" stroke-width="3"/>
          <text x="150" y="130" text-anchor="middle" fill="#38BDF8" font-size="13" font-weight="700" class="svg-label">Battery</text>
          <circle cx="610" cy="125" r="34" fill="#FACC15" stroke="#FEF08A" stroke-width="4" class="pulse-slow"/>
          <text x="610" y="130" text-anchor="middle" fill="#78350F" font-size="13" font-weight="700" class="svg-label">Bulb</text>
          <rect x="335" y="34" width="90" height="30" rx="8" fill="#0F766E" stroke="#5EEAD4" stroke-width="2"/>
          <text x="380" y="54" text-anchor="middle" fill="#FFFFFF" font-size="12" font-weight="700" class="svg-label">Switch ON</text>
          <text x="380" y="226" text-anchor="middle" fill="#FDE68A" font-size="13" font-weight="700" class="svg-label">V = I × R (Closed Circuit / بند سرکٹ)</text>
        </svg>
        """

    if sim_type == "solar_system":
        return """
        <svg viewBox="0 0 760 250" class="sim-svg" aria-label="Solar System">
          <circle cx="95" cy="125" r="42" fill="#F59E0B" stroke="#FEF08A" stroke-width="4" class="pulse-slow"/>
          <text x="95" y="186" text-anchor="middle" fill="#FEF08A" font-size="12" font-weight="700" class="svg-label">Sun / سورج</text>
          <circle cx="195" cy="125" r="8" fill="#94A3B8"/><text x="195" y="152" text-anchor="middle" fill="#CBD5E1" font-size="11" class="svg-label">Mercury</text>
          <circle cx="265" cy="125" r="12" fill="#D97706"/><text x="265" y="156" text-anchor="middle" fill="#FDE68A" font-size="11" class="svg-label">Venus</text>
          <circle cx="345" cy="125" r="14" fill="#0284C7" stroke="#34D399" stroke-width="2"/><text x="345" y="160" text-anchor="middle" fill="#7DD3FC" font-size="12" font-weight="700" class="svg-label">Earth / زمین</text>
          <circle cx="425" cy="125" r="10" fill="#DC2626"/><text x="425" y="154" text-anchor="middle" fill="#FCA5A5" font-size="11" class="svg-label">Mars</text>
          <circle cx="535" cy="125" r="28" fill="#F59E0B" stroke="#FDE68A" stroke-width="2"/><text x="535" y="174" text-anchor="middle" fill="#FDE68A" font-size="12" font-weight="700" class="svg-label">Jupiter</text>
          <ellipse cx="660" cy="125" rx="34" ry="10" fill="none" stroke="#FDE047" stroke-width="3"/>
          <circle cx="660" cy="125" r="20" fill="#EAB308"/><text x="660" y="170" text-anchor="middle" fill="#FEF08A" font-size="11" class="svg-label">Saturn</text>
        </svg>
        """

    if sim_type == "fractions":
        return """
        <svg viewBox="0 0 760 250" class="sim-svg" aria-label="Fractions Visual">
          <circle cx="220" cy="125" r="78" fill="#1E293B" stroke="#38BDF8" stroke-width="3"/>
          <path d="M220,125 L220,47 A78,78 0 0,1 298,125 Z" fill="#14B8A6"/>
          <path d="M220,125 L298,125 A78,78 0 0,1 220,203 Z" fill="#0D9488"/>
          <line x1="220" y1="47" x2="220" y2="203" stroke="#F8FAFC" stroke-width="2"/>
          <line x1="142" y1="125" x2="298" y2="125" stroke="#F8FAFC" stroke-width="2"/>
          <text x="220" y="232" text-anchor="middle" fill="#5EEAD4" font-size="14" font-weight="700" class="svg-label">2/4 = 1/2 (Half / آدھا)</text>
          <rect x="420" y="90" width="260" height="44" rx="8" fill="#1E293B" stroke="#38BDF8" stroke-width="2"/>
          <rect x="420" y="90" width="65" height="44" rx="6" fill="#0F766E"/>
          <rect x="485" y="90" width="130" height="44" fill="#D97706"/>
          <text x="550" y="164" text-anchor="middle" fill="#FDE68A" font-size="14" font-weight="700" class="svg-label">1/4 + 2/4 = 3/4</text>
        </svg>
        """

    if sim_type == "place_value":
        return """
        <svg viewBox="0 0 760 250" class="sim-svg" aria-label="Place Value">
          <rect x="60" y="45" width="180" height="140" rx="12" fill="#0F766E" stroke="#5EEAD4" stroke-width="2"/>
          <text x="150" y="108" text-anchor="middle" fill="#FFFFFF" font-size="34" font-weight="800">300</text>
          <text x="150" y="146" text-anchor="middle" fill="#CCFBF1" font-size="14" class="svg-label">3 Hundreds / سینکڑے</text>
          <rect x="290" y="70" width="180" height="115" rx="12" fill="#0284C7" stroke="#7DD3FC" stroke-width="2"/>
          <text x="380" y="126" text-anchor="middle" fill="#FFFFFF" font-size="32" font-weight="800">20</text>
          <text x="380" y="158" text-anchor="middle" fill="#E0F2FE" font-size="14" class="svg-label">2 Tens / دہائیاں</text>
          <rect x="520" y="95" width="180" height="90" rx="12" fill="#D97706" stroke="#FDE68A" stroke-width="2"/>
          <text x="610" y="142" text-anchor="middle" fill="#FFFFFF" font-size="30" font-weight="800">6</text>
          <text x="610" y="170" text-anchor="middle" fill="#FEF3C7" font-size="14" class="svg-label">6 Ones / اکائیاں</text>
          <text x="380" y="226" text-anchor="middle" fill="#FACC15" font-size="15" font-weight="700" class="svg-label">300 + 20 + 6 = 326 PKR</text>
        </svg>
        """

    if sim_type == "heart_lungs":
        return """
        <svg viewBox="0 0 760 250" class="sim-svg" aria-label="Heart and Lungs">
          <ellipse cx="250" cy="120" rx="75" ry="70" fill="#0284C7" opacity="0.45" stroke="#38BDF8" stroke-width="3" class="pulse-slow"/>
          <text x="250" y="125" text-anchor="middle" fill="#E0F2FE" font-size="15" font-weight="700" class="svg-label">Lungs / پھیپھڑے (O₂)</text>
          <path d="M330,105 L440,105" stroke="#34D399" stroke-width="4" stroke-dasharray="8 5" class="flow-dash"/>
          <path d="M440,145 L330,145" stroke="#F87171" stroke-width="4" stroke-dasharray="8 5" class="flow-dash"/>
          <circle cx="515" cy="125" r="56" fill="#DC2626" stroke="#FCA5A5" stroke-width="3" class="pulse-slow"/>
          <text x="515" y="130" text-anchor="middle" fill="#FFFFFF" font-size="15" font-weight="700" class="svg-label">Heart / دل</text>
        </svg>
        """

    if sim_type in {"forces_motion", "light_sound"}:
        return """
        <svg viewBox="0 0 760 250" class="sim-svg" aria-label="Physics Waves and Motion">
          <path d="M50,130 Q120,40 190,130 T330,130 T470,130 T610,130 T710,130" fill="none" stroke="#38BDF8" stroke-width="4" stroke-dasharray="10 6" class="flow-dash"/>
          <line x1="50" y1="130" x2="710" y2="130" stroke="#475569" stroke-width="2" stroke-dasharray="4 4"/>
          <text x="380" y="218" text-anchor="middle" fill="#FDE68A" font-size="14" font-weight="700" class="svg-label">Motion, Force & Wave Propagation</text>
        </svg>
        """

    return ""


def build_simulation_html(
    lesson: Lesson,
    locale: Locale,
    *,
    visual_mode: str = "2.5D",
    style: str = "process_flow",
    enable_narration: bool = True,
    enable_subtitles: bool = True,
    scene_audio_uris: list[str | None] | None = None,
) -> str:
    """Return a self-contained HTML5/CSS3/JS animated simulation player."""
    scenes = build_lesson_scenes(lesson, locale, style=style)
    audio_list = scene_audio_uris or [None] * len(scenes)
    scenes_payload = []
    for idx, s in enumerate(scenes):
        item = asdict(s)
        item["audio_uri"] = audio_list[idx] if idx < len(audio_list) else None
        scenes_payload.append(item)
    scenes_json = json.dumps(scenes_payload, ensure_ascii=False)
    is_ur = locale == Locale.UR
    direction = "rtl" if is_ur else "ltr"
    lang_code = "ur-PK" if is_ur else "en-US"
    lang_badge = "UR" if is_ur else "EN"
    subject_upper = html.escape(lesson.subject_slug.upper())
    style_label = html.escape(style.replace("_", " "))
    mode_safe = visual_mode if visual_mode in {"2D", "2.5D", "3D"} else "2.5D"
    visual_sim_type = detect_visual_simulation_type(lesson)
    visual_svg = _build_visual_svg(visual_sim_type, is_ur)
    sim_kind_badge = "VISUAL DIAGRAM" if visual_sim_type != "text" else "TEXTUAL WALKTHROUGH"

    return f"""<!DOCTYPE html>
<html lang="{lang_code}" dir="{direction}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Ustaad AI Simulation — {html.escape(lesson.title.get(locale))}</title>
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    overflow: hidden;
    background: transparent;
    font-family: {'"Noto Naskh Arabic", "Segoe UI", Tahoma, sans-serif' if is_ur else '"Inter", "Segoe UI", system-ui, sans-serif'};
    color: #F8FAFC;
  }}
  .studio-shell {{
    background: linear-gradient(160deg, #091529 0%, #0F2342 55%, #0A1931 100%);
    border-radius: 16px;
    border: 1px solid #1E3A5F;
    overflow: hidden;
    box-shadow: 0 14px 36px rgba(2, 6, 23, 0.35);
  }}
  .stage-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 14px 18px 8px 18px;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .meta-top {{
    font-size: 11px;
    letter-spacing: 0.08em;
    color: #38BDF8;
    font-weight: 700;
    text-transform: uppercase;
  }}
  .meta-right {{
    font-size: 11px;
    color: #94A3B8;
    font-weight: 600;
  }}
  .stage-title {{
    margin: 4px 18px 10px 18px;
    font-size: 19px;
    font-weight: 700;
    color: #FFFFFF;
  }}
  .progress-track {{
    height: 4px;
    background: rgba(148, 163, 184, 0.2);
    width: 100%;
  }}
  .progress-fill {{
    height: 100%;
    background: linear-gradient(90deg, #14B8A6, #38BDF8);
    width: 16.6%;
    transition: width 0.4s ease;
  }}
  .canvas-area {{
    position: relative;
    padding: 16px 18px 12px 18px;
    min-height: 270px;
    background-image:
      linear-gradient(rgba(56, 189, 248, 0.05) 1px, transparent 1px),
      linear-gradient(90deg, rgba(56, 189, 248, 0.05) 1px, transparent 1px);
    background-size: 28px 28px;
    perspective: 1100px;
  }}
  .stepper {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: 0 auto 18px auto;
    max-width: 780px;
    position: relative;
  }}
  .stepper::before {{
    content: "";
    position: absolute;
    left: 20px;
    right: 20px;
    top: 50%;
    height: 2px;
    background: rgba(148, 163, 184, 0.35);
    z-index: 0;
  }}
  .step-dot {{
    width: 30px;
    height: 30px;
    border-radius: 50%;
    border: 2px solid #475569;
    background: #0F172A;
    color: #CBD5E1;
    font-weight: 700;
    font-size: 12px;
    cursor: pointer;
    z-index: 1;
    transition: all 0.25s ease;
  }}
  .step-dot.active {{
    background: #38BDF8;
    border-color: #E0F2FE;
    color: #082F49;
    transform: scale(1.15);
    box-shadow: 0 0 14px rgba(56, 189, 248, 0.65);
  }}
  .step-dot.done {{
    background: #0F766E;
    border-color: #2DD4BF;
    color: #FFFFFF;
  }}
  .sim-svg {{
    width: 100%;
    max-width: 760px;
    height: 245px;
    display: block;
    margin: 0 auto;
  }}
  @keyframes dashFlow {{
    to {{ stroke-dashoffset: -42; }}
  }}
  @keyframes pulseSlow {{
    0%, 100% {{ transform: scale(1); opacity: 0.92; }}
    50% {{ transform: scale(1.06); opacity: 1; }}
  }}
  .flow-dash {{
    animation: dashFlow 1.6s linear infinite;
  }}
  .pulse-slow {{
    transform-box: fill-box;
    transform-origin: center;
    animation: pulseSlow 2.6s ease-in-out infinite;
  }}
  .vis-part {{
    transition: opacity 0.35s ease, filter 0.35s ease;
  }}
  .vis-part.dimmed {{
    opacity: 0.28;
  }}
  .vis-part.focused {{
    opacity: 1;
    filter: drop-shadow(0 0 8px rgba(56, 189, 248, 0.55));
  }}
  .scene-card {{
    max-width: 780px;
    margin: 0 auto;
    background: rgba(10, 22, 43, 0.92);
    border: 1px solid rgba(56, 189, 248, 0.35);
    border-radius: 14px;
    padding: 20px 22px;
    box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
    transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.3s ease;
  }}
  .mode-2d .scene-card {{
    transform: none;
  }}
  .mode-25d .scene-card {{
    transform: rotateX(4deg) rotateY(-3deg) rotateZ(-1.2deg);
  }}
  .mode-3d .scene-card {{
    transform: rotateX(9deg) rotateY(8deg) translateZ(18px);
    box-shadow: -14px 24px 44px rgba(2, 6, 23, 0.65), 0 0 24px rgba(20, 184, 166, 0.22);
  }}
  .scene-tag {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #38BDF8;
    margin-bottom: 6px;
  }}
  .scene-heading {{
    font-size: 20px;
    font-weight: 700;
    color: #FACC15;
    margin: 0 0 10px 0;
    line-height: 1.4;
  }}
  .scene-body {{
    font-size: 15.5px;
    line-height: 1.75;
    color: #E2E8F0;
    margin: 0 0 14px 0;
  }}
  .scene-pill {{
    display: inline-block;
    padding: 4px 12px;
    border-radius: 999px;
    background: rgba(56, 189, 248, 0.16);
    border: 1px solid rgba(56, 189, 248, 0.45);
    color: #7DD3FC;
    font-size: 12px;
    font-weight: 600;
  }}
  .subtitle-box {{
    max-width: 780px;
    margin: 14px auto 0 auto;
    background: rgba(2, 6, 23, 0.82);
    border: 1px solid rgba(148, 163, 184, 0.25);
    border-radius: 10px;
    padding: 11px 16px;
    text-align: center;
    font-size: 14px;
    line-height: 1.6;
    color: #F1F5F9;
    min-height: 54px;
  }}
  .controls-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    background: #081324;
    border-top: 1px solid #1E3A5F;
  }}
  .ctrl-group {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  button.ctrl {{
    border: 1px solid #334155;
    background: #13233C;
    color: #F8FAFC;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    min-height: 36px;
  }}
  button.ctrl:hover {{ background: #1E3A5F; }}
  button.ctrl.primary {{ background: #0284C7; border-color: #38BDF8; color: #FFFFFF; }}
  button.ctrl.active-green {{ background: #059669; border-color: #34D399; color: #FFFFFF; }}
  button.ctrl.active-amber {{ background: #D97706; border-color: #FBBF24; color: #FFFFFF; }}
  button.ctrl.active-teal {{ background: #0D9488; border-color: #2DD4BF; color: #FFFFFF; }}
  select.ctrl-select {{
    background: #13233C;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 7px 10px;
    font-size: 12.5px;
    min-height: 36px;
  }}
  .voice-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    padding: 10px 16px;
    background: #0B1930;
    border-top: 1px solid #1E3A5F;
    font-size: 12.5px;
  }}
  .transcript-box {{
    padding: 10px 16px 14px 16px;
    background: #071120;
    border-top: 1px solid #1E293B;
    font-size: 12.5px;
    color: #CBD5E1;
    line-height: 1.6;
  }}
  .voice-note {{
    color: #FBBF24;
    font-size: 11.5px;
  }}
</style>
</head>
<body>
<div class="studio-shell mode-{mode_safe.replace('.', '').lower()}" id="studioShell">
  <div class="stage-header">
    <div class="meta-top" id="metaTop">USTAAD AI {mode_safe} SIMULATION • {subject_upper} • SCENE 1/{len(scenes)}</div>
    <div class="meta-right" id="metaRight">{sim_kind_badge} • {mode_safe} • {lang_badge} • {style_label}</div>
  </div>
  <div class="stage-title" id="stageTitle"></div>
  <div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

  <div class="canvas-area">
    <div class="stepper" id="stepper"></div>
    <div class="scene-card" id="sceneCard">
      {visual_svg if visual_svg else '<div class="scene-tag" id="sceneTag"></div><h2 class="scene-heading" id="sceneHeading"></h2><p class="scene-body" id="sceneBody"></p><span class="scene-pill" id="scenePill"></span>'}
    </div>
    <div class="subtitle-box" id="subtitleBox"></div>
  </div>

  <div class="controls-bar">
    <div class="ctrl-group">
      <button class="ctrl" id="btnRestart" title="Restart">↻</button>
      <button class="ctrl" id="btnPrev" title="Previous">⏮</button>
      <button class="ctrl primary" id="btnPlay">▶ Play</button>
      <button class="ctrl" id="btnNext" title="Next">⏭</button>
    </div>
    <div class="ctrl-group">
      <button class="ctrl" data-mode="2D" id="mode2D">2D</button>
      <button class="ctrl" data-mode="2.5D" id="mode25D">2.5D</button>
      <button class="ctrl" data-mode="3D" id="mode3D">3D</button>
      <select class="ctrl-select" id="speedSel" aria-label="Playback Speed">
        <option value="0.75">0.75x</option>
        <option value="1" selected>1x</option>
        <option value="1.25">1.25x</option>
        <option value="1.5">1.5x</option>
      </select>
    </div>
    <div class="ctrl-group">
      <button class="ctrl" id="btnNarration">🔊 Narration</button>
      <button class="ctrl" id="btnSubtitles">💬 Subtitles</button>
      <button class="ctrl active-amber" id="btnLabels">🏷 Labels</button>
      <button class="ctrl active-teal" id="btnExport">⬇ Export WebM</button>
    </div>
  </div>

  <div class="voice-bar">
    <strong style="color:#38BDF8;">VOICE PERSONA:</strong>
    <select class="ctrl-select" id="personaSel">
      <option value="woman">Woman — Clear, warm voice (خاتون)</option>
      <option value="man">Man — Deep, steady voice (مرد)</option>
      <option value="girl">Girl — Bright, youthful voice (لڑکی)</option>
      <option value="boy">Boy — Clear, friendly youth voice (لڑکا)</option>
    </select>
    <button class="ctrl" id="btnReplayVoice">🔊 Replay Step Voice</button>
    <span class="voice-note" id="voiceNote"></span>
  </div>

  <div class="transcript-box" id="transcriptBox"></div>
</div>

<audio id="sceneAudio" preload="none" style="display:none;"></audio>
<canvas id="exportCanvas" width="960" height="540" style="display:none;"></canvas>

<script>
const SCENES = {scenes_json};
const LANG_CODE = "{lang_code}";
const SUBJECT_UPPER = "{subject_upper}";
const LANG_BADGE = "{lang_badge}";
const STYLE_LABEL = "{style_label}";

let currentIdx = 0;
let playing = false;
let visualMode = "{mode_safe}";
let speed = 1.0;
let narrationOn = {"true" if enable_narration else "false"};
let subtitlesOn = {"true" if enable_subtitles else "false"};
let labelsOn = true;
let timerId = null;
let subtitleTimerId = null;

const shell = document.getElementById("studioShell");
const metaTop = document.getElementById("metaTop");
const metaRight = document.getElementById("metaRight");
const stageTitle = document.getElementById("stageTitle");
const progressFill = document.getElementById("progressFill");
const stepper = document.getElementById("stepper");
const sceneTag = document.getElementById("sceneTag");
const sceneHeading = document.getElementById("sceneHeading");
const sceneBody = document.getElementById("sceneBody");
const scenePill = document.getElementById("scenePill");
const subtitleBox = document.getElementById("subtitleBox");
const transcriptBox = document.getElementById("transcriptBox");
const voiceNote = document.getElementById("voiceNote");

function updateModeButtons() {{
  shell.className = "studio-shell mode-" + visualMode.replace(".", "").toLowerCase();
  ["2D", "2.5D", "3D"].forEach(m => {{
    const el = document.getElementById("mode" + m.replace(".", ""));
    el.className = "ctrl" + (m === visualMode ? " primary" : "");
  }});
  metaRight.textContent = visualMode + " • " + LANG_BADGE + " • " + STYLE_LABEL;
  const s = SCENES[currentIdx];
  metaTop.textContent = "USTAAD AI " + visualMode + " SIMULATION • " + SUBJECT_UPPER + " • SCENE " + s.step + "/" + s.total;
}}

function updateToggleButtons() {{
  document.getElementById("btnNarration").className = "ctrl" + (narrationOn ? " active-green" : "");
  document.getElementById("btnSubtitles").className = "ctrl" + (subtitlesOn ? " active-amber" : "");
  document.getElementById("btnLabels").className = "ctrl" + (labelsOn ? " active-amber" : "");
  subtitleBox.style.display = subtitlesOn ? "block" : "none";
  if (sceneTag) sceneTag.style.display = labelsOn ? "block" : "none";
  if (scenePill) scenePill.style.display = labelsOn ? "inline-block" : "none";
  document.querySelectorAll(".svg-label").forEach(el => {{
    el.style.display = labelsOn ? "block" : "none";
  }});
}}

function animateSubtitles(text) {{
  clearInterval(subtitleTimerId);
  if (!subtitlesOn) return;
  subtitleBox.textContent = "";
  let i = 0;
  const stepMs = Math.max(14, Math.round(28 / speed));
  subtitleTimerId = setInterval(() => {{
    i += 2;
    subtitleBox.textContent = text.slice(0, i);
    if (i >= text.length) clearInterval(subtitleTimerId);
  }}, stepMs);
}}

const sceneAudio = document.getElementById("sceneAudio");

const PERSONA_CONFIG = {{
  man:   {{ rate: 0.94, pitch: 0.78, audioRate: 0.88, hints: ["male", "man", "daniel", "david", "alex", "rishi", "asad"] }},
  woman: {{ rate: 0.98, pitch: 1.05, audioRate: 1.00, hints: ["female", "woman", "samantha", "zira", "karen", "veena", "uzma", "aria"] }},
  girl:  {{ rate: 1.04, pitch: 1.32, audioRate: 1.16, hints: ["female", "girl", "samantha", "ana", "tessa", "victoria"] }},
  boy:   {{ rate: 1.02, pitch: 1.18, audioRate: 1.08, hints: ["male", "boy", "fred", "junior", "daniel", "ryan"] }},
}};

function stopAudio() {{
  try {{
    sceneAudio.pause();
    sceneAudio.currentTime = 0;
  }} catch (e) {{}}
  if ("speechSynthesis" in window) {{
    window.speechSynthesis.cancel();
  }}
}}

function speakCurrent() {{
  stopAudio();
  if (!narrationOn) return;
  const s = SCENES[currentIdx];
  const personaKey = document.getElementById("personaSel").value || "woman";
  const pCfg = PERSONA_CONFIG[personaKey] || PERSONA_CONFIG.woman;

  // Primary path: real synthesized MP3 audio (guarantees Urdu & English work on every device)
  if (s.audio_uri) {{
    sceneAudio.src = s.audio_uri;
    sceneAudio.preservesPitch = false;
    sceneAudio.mozPreservesPitch = false;
    sceneAudio.webkitPreservesPitch = false;
    sceneAudio.playbackRate = Math.max(0.65, Math.min(1.6, speed * pCfg.audioRate));
    voiceNote.textContent = "Audio TTS (" + LANG_BADGE + " • " + personaKey + ")";
    const playPromise = sceneAudio.play();
    if (playPromise && playPromise.catch) {{
      playPromise.catch(() => {{
        voiceNote.textContent = "Click ▶ Play or Replay Step Voice to start audio.";
      }});
    }}
    return;
  }}

  // Fallback path: browser Web Speech API
  if (!("speechSynthesis" in window)) {{
    voiceNote.textContent = "Audio narration unavailable in this browser; subtitles remain active.";
    return;
  }}
  const utter = new SpeechSynthesisUtterance(s.narration);
  utter.lang = LANG_CODE;
  utter.rate = Math.max(0.6, Math.min(1.6, speed * pCfg.rate));
  utter.pitch = pCfg.pitch;

  const voices = window.speechSynthesis.getVoices() || [];
  const prefix = LANG_CODE.split("-")[0].toLowerCase();
  const langVoices = voices.filter(v => (v.lang || "").toLowerCase().startsWith(prefix));
  let matched = langVoices.find(v => pCfg.hints.some(h => (v.name || "").toLowerCase().includes(h))) || langVoices[0];
  if (!matched && prefix === "ur") {{
    matched = voices.find(v => (v.lang || "").toLowerCase().startsWith("hi"));
  }}
  if (matched) {{
    utter.voice = matched;
    voiceNote.textContent = "Browser voice: " + matched.name + " (" + personaKey + ")";
  }} else {{
    voiceNote.textContent = "Default browser voice (" + personaKey + ")";
  }}
  window.speechSynthesis.speak(utter);
}}

function renderScene(speak = false) {{
  const s = SCENES[currentIdx];
  stageTitle.textContent = s.title;
  progressFill.style.width = ((s.step / s.total) * 100) + "%";
  if (sceneTag) sceneTag.textContent = s.tag;
  if (sceneHeading) sceneHeading.textContent = s.title;
  if (sceneBody) sceneBody.textContent = s.body;
  if (scenePill) scenePill.textContent = s.badge;
  transcriptBox.innerHTML = "<strong style='color:#38BDF8;'>STEP " + s.step + " VOICE-OVER (" + LANG_BADGE + "):</strong> " + s.narration;

  // Synchronize animated visual diagram parts with the active step (1..6)
  document.querySelectorAll(".vis-part").forEach(part => {{
    const stepsAttr = (part.getAttribute("data-steps") || "").split(",");
    if (stepsAttr.includes(String(s.step))) {{
      part.classList.remove("dimmed");
      part.classList.add("focused");
    }} else {{
      part.classList.remove("focused");
      part.classList.add("dimmed");
    }}
  }});

  stepper.innerHTML = "";
  SCENES.forEach((sc, idx) => {{
    const btn = document.createElement("button");
    btn.className = "step-dot" + (idx === currentIdx ? " active" : idx < currentIdx ? " done" : "");
    btn.textContent = sc.step;
    btn.onclick = () => {{ currentIdx = idx; renderScene(true); }};
    stepper.appendChild(btn);
  }});

  updateModeButtons();
  updateToggleButtons();
  animateSubtitles(s.subtitle);
  if (speak) speakCurrent();
}}

function scheduleNext() {{
  clearTimeout(timerId);
  if (!playing) return;
  const delay = Math.round(5200 / speed);
  timerId = setTimeout(() => {{
    if (currentIdx < SCENES.length - 1) {{
      currentIdx += 1;
      renderScene(true);
      scheduleNext();
    }} else {{
      playing = false;
      document.getElementById("btnPlay").textContent = "▶ Play";
    }}
  }}, delay);
}}

document.getElementById("btnPlay").onclick = () => {{
  playing = !playing;
  document.getElementById("btnPlay").textContent = playing ? "⏸ Pause" : "▶ Play";
  if (playing) {{
    if (currentIdx === SCENES.length - 1) currentIdx = 0;
    renderScene(true);
    scheduleNext();
  }} else {{
    clearTimeout(timerId);
    stopAudio();
  }}
}};

document.getElementById("btnRestart").onclick = () => {{
  currentIdx = 0;
  renderScene(true);
  if (playing) scheduleNext();
}};
document.getElementById("btnPrev").onclick = () => {{
  currentIdx = Math.max(0, currentIdx - 1);
  renderScene(true);
}};
document.getElementById("btnNext").onclick = () => {{
  currentIdx = Math.min(SCENES.length - 1, currentIdx + 1);
  renderScene(true);
}};
["2D", "2.5D", "3D"].forEach(m => {{
  document.getElementById("mode" + m.replace(".", "")).onclick = () => {{
    visualMode = m;
    updateModeButtons();
  }};
}});
document.getElementById("speedSel").onchange = (e) => {{ speed = parseFloat(e.target.value) || 1.0; }};
document.getElementById("btnNarration").onclick = () => {{
  narrationOn = !narrationOn;
  if (!narrationOn) stopAudio();
  updateToggleButtons();
}};
document.getElementById("personaSel").onchange = () => {{
  if (narrationOn) speakCurrent();
}};
document.getElementById("btnSubtitles").onclick = () => {{
  subtitlesOn = !subtitlesOn;
  updateToggleButtons();
  if (subtitlesOn) animateSubtitles(SCENES[currentIdx].subtitle);
}};
document.getElementById("btnLabels").onclick = () => {{
  labelsOn = !labelsOn;
  updateToggleButtons();
}};
document.getElementById("btnReplayVoice").onclick = () => {{
  narrationOn = true;
  updateToggleButtons();
  speakCurrent();
}};

// Client-side WebM video export via HTML5 Canvas + MediaRecorder (0 server CPU)
document.getElementById("btnExport").onclick = async () => {{
  const btn = document.getElementById("btnExport");
  if (!window.MediaRecorder || !HTMLCanvasElement.prototype.captureStream) {{
    alert("Browser video recording is not supported in this browser. Use the Download Offline HTML button below instead.");
    return;
  }}
  btn.textContent = "⏳ Recording...";
  btn.disabled = true;
  const canvas = document.getElementById("exportCanvas");
  const ctx = canvas.getContext("2d");
  const stream = canvas.captureStream(24);
  const recorder = new MediaRecorder(stream, {{ mimeType: "video/webm" }});
  const chunks = [];
  recorder.ondataavailable = (e) => {{ if (e.data.size > 0) chunks.push(e.data); }};
  recorder.onstop = () => {{
    const blob = new Blob(chunks, {{ type: "video/webm" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "ustaad_ai_simulation.webm";
    a.click();
    URL.revokeObjectURL(url);
    btn.textContent = "⬇ Export WebM";
    btn.disabled = false;
  }};
  recorder.start();
  for (let i = 0; i < SCENES.length; i++) {{
    const s = SCENES[i];
    ctx.fillStyle = "#091529";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#38BDF8";
    ctx.font = "bold 20px sans-serif";
    ctx.fillText("USTAAD AI " + visualMode + " SIMULATION • SCENE " + s.step + "/" + s.total, 48, 64);
    ctx.fillStyle = "#FACC15";
    ctx.font = "bold 30px sans-serif";
    ctx.fillText(s.title.slice(0, 56), 48, 128);
    ctx.fillStyle = "#E2E8F0";
    ctx.font = "22px sans-serif";
    const words = s.body.split(" ");
    let line = "", y = 195;
    for (const w of words) {{
      if ((line + w).length > 62) {{
        ctx.fillText(line, 48, y);
        line = w + " ";
        y += 36;
        if (y > 460) break;
      }} else {{
        line += w + " ";
      }}
    }}
    if (line && y <= 460) ctx.fillText(line, 48, y);
    await new Promise(r => setTimeout(r, 1400));
  }}
  recorder.stop();
}};

if ("speechSynthesis" in window) {{
  window.speechSynthesis.onvoiceschanged = () => {{}};
}}
renderScene(false);
</script>
</body>
</html>
"""
