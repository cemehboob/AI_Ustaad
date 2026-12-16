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
    <div class="meta-right" id="metaRight">{mode_safe} • {lang_badge} • {style_label}</div>
  </div>
  <div class="stage-title" id="stageTitle"></div>
  <div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

  <div class="canvas-area">
    <div class="stepper" id="stepper"></div>
    <div class="scene-card" id="sceneCard">
      <div class="scene-tag" id="sceneTag"></div>
      <h2 class="scene-heading" id="sceneHeading"></h2>
      <p class="scene-body" id="sceneBody"></p>
      <span class="scene-pill" id="scenePill"></span>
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
  sceneTag.style.display = labelsOn ? "block" : "none";
  scenePill.style.display = labelsOn ? "inline-block" : "none";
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
  sceneTag.textContent = s.tag;
  sceneHeading.textContent = s.title;
  sceneBody.textContent = s.body;
  scenePill.textContent = s.badge;
  transcriptBox.innerHTML = "<strong style='color:#38BDF8;'>STEP " + s.step + " VOICE-OVER (" + LANG_BADGE + "):</strong> " + s.narration;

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
