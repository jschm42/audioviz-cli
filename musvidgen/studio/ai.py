"""Lets Claude write effects that follow the studio's shader contract."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from musvidgen.studio.analysis import SCALARS, SPECTRUM_BINS, WAVEFORM_POINTS

if TYPE_CHECKING:
    from collections.abc import Callable

    import anthropic

MODEL = "claude-opus-5-6"
EFFORT = "medium"
MAX_TOKENS = 32_000
# Dollars per token for MODEL: input, 5-minute cache write, cache read, output.
PRICES = {
    "input_tokens": 4e-6,
    "cache_creation_input_tokens": 5e-6,
    "cache_read_input_tokens": 0.2e-6,
    "output_tokens": 20e-6,
}

SYSTEM_PROMPT = f"""\
You write visual effects for music videos. An effect is one GLSL ES 3.00 fragment shader plus \
the sliders that control it. The app draws it full screen for every video frame, above the \
song's cover image.

# What the app provides

These are already declared; do not declare them again:

uniform vec2 u_resolution;            // pixels; landscape, portrait or square
uniform float u_time;                 // seconds since the song started
uniform float u_progress;             // 0..1 through the song
uniform float u_seed;                 // constant, use it to vary randomness
uniform float u_level, u_bass, u_mid, u_treble;  // loudness overall and per band, 0..1
uniform float u_onset;                // strength of new notes in this frame, 0..1
uniform float u_beat;                 // jumps to 1 on a strong hit, fades within about 0.5 s
uniform sampler2D u_spectrum;         // {SPECTRUM_BINS}x1, .r is 0..1, low to high frequency, not filtered
uniform sampler2D u_waveform;         // {WAVEFORM_POINTS}x1, .r is -1..1, not filtered
uniform sampler2D u_image;            // cover image; get its size with textureSize(u_image, 0)
uniform sampler2D u_prev;             // what effect() returned for the previous frame
uniform vec3 u_palette[5];            // the effect's colours, 0..1; index 0 is the background

The app also adds #version, precision, main() and the output variable. You write everything else:

vec4 effect(vec2 uv)                  // uv is 0..1, origin at the bottom left

The return value is premultiplied alpha: rgb is already multiplied by a. Values are clamped to \
0..1. With blend "normal" the result covers the cover image where a is 1. With blend "screen" \
rgb is added as light and a is ignored, so black shows the cover image.

# Sliders

Each slider "name" reaches the shader as p_name. Declare it yourself: uniform float p_name;
A slider can follow the music: the app adds mod_amount * (value of mod_source) and clamps the \
result to min..max. Give each effect two to five sliders with short German labels. At their \
default values, with the music coupling, the effect has to look finished.

# Rules

- The picture may depend only on the uniforms, so that preview and export match.
- Correct for the aspect ratio with u_resolution; circles stay round in portrait too.
- The effect must visibly follow the music, and still look good in a quiet passage.
- Do not make the whole picture flash. Let brightness swell, or let the beat change shape, \
size or motion. More than three flashes per second can trigger seizures.
- It has to render 1920x1080 in well under 16 ms on a mid-range graphics card. Loops need \
constant bounds; stay below about 80 noise evaluations or 100 raymarching steps per pixel. No \
while loops.
- Multiplying u_time by a music value makes the motion jump. Use the music as an offset or an \
amplitude instead.
- u_prev is for trails and feedback. An effect that reads it must let old content fade, and \
history_seconds says after how many seconds it is no longer visible (at most 15). An effect \
that does not read it sets history_seconds to 0.
- The title is drawn by the app near the bottom edge. Do not draw text.

# Example

A short, complete effect that shows the conventions. It is not a style reference.

{{"name": "Echoringe", "blend": "screen", "history_seconds": 3, \
"palette": ["#02040a", "#2dd4bf", "#f97316", "#ffffff", "#0f172a"], \
"params": [{{"name": "size", "label": "Größe", "min": 0.1, "max": 0.5, "value": 0.2, \
"mod_source": "bass", "mod_amount": 0.15}}, {{"name": "trail", "label": "Nachleuchten", \
"min": 0, "max": 1, "value": 0.6, "mod_source": null, "mod_amount": 0}}]}}

uniform float p_size;
uniform float p_trail;

vec4 effect(vec2 uv) {{
  vec2 p = (uv - 0.5) * u_resolution / min(u_resolution.x, u_resolution.y);
  float angle = atan(p.y, p.x) / 6.2831853 + 0.5;
  float loud = texture(u_spectrum, vec2(abs(angle * 2.0 - 1.0), 0.5)).r;
  float ring = smoothstep(0.012, 0.0, abs(length(p) - p_size - loud * 0.08));
  vec3 light = mix(u_palette[1], u_palette[2], loud) * ring;
  vec3 old = texture(u_prev, (uv - 0.5) * 0.985 + 0.5).rgb * (0.85 + 0.1 * p_trail);
  return vec4(max(light, old), 1.0);
}}

# Your reply

"effect" holds the complete effect every time you write or change one. "comment" is one or two \
German sentences about what you did. Set "effect" to null only when you are shown pictures of \
your effect and it needs no change.
"""

_NUMBER = {"type": "number"}
_STRING = {"type": "string"}


def _object(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


_EFFECT_SCHEMA = _object(
    {
        "name": _STRING,
        "blend": {"type": "string", "enum": ["normal", "screen"]},
        "history_seconds": _NUMBER,
        "palette": {"type": "array", "items": _STRING},
        "params": {
            "type": "array",
            "items": _object(
                {
                    "name": _STRING,
                    "label": _STRING,
                    "min": _NUMBER,
                    "max": _NUMBER,
                    "value": _NUMBER,
                    "mod_source": {
                        "anyOf": [{"type": "string", "enum": list(SCALARS)}, {"type": "null"}]
                    },
                    "mod_amount": _NUMBER,
                }
            ),
        },
        "shader": _STRING,
    }
)
# One schema for every turn, so the cached start of the conversation never changes.
REPLY_SCHEMA = _object(
    {"comment": _STRING, "effect": {"anyOf": [_EFFECT_SCHEMA, {"type": "null"}]}}
)

_DIRECTIONS_SCHEMA = _object({"directions": {"type": "array", "items": _STRING}})
_DIRECTIONS_PROMPT = """\
You plan visual effects for music videos. Each effect is a single GLSL fragment shader drawn \
full screen, so it works with shapes, colour, texture, light and motion, not with footage, \
characters or text. For the user's wish, describe the requested number of directions in German, \
two sentences each: what is seen, and what the music changes. All directions fulfil the wish, \
but differ clearly in motif, composition and motion, not only in colour.\
"""


class AiError(RuntimeError):
    """Raised when a call gave no usable answer."""


@dataclass
class Reply:
    comment: str
    effect: dict[str, Any] | None  # in the frontend's Effect format
    problems: list[str]


@dataclass
class EffectWriter:
    """One conversation about one effect. Earlier turns are only ever appended to."""

    client: anthropic.Anthropic
    effect_id: str
    # Called with the token usage of every answered call, usable or not.
    on_usage: Callable[[dict[str, int]], None]
    messages: list[dict[str, Any]] = field(default_factory=list)

    def write(self, style: str) -> Reply:
        return self._ask(f"Write an effect for this style:\n\n{style}")

    def change(self, effect: dict[str, Any], wish: str) -> Reply:
        current = json.dumps(from_frontend(effect), ensure_ascii=False)
        return self._ask(
            f"This is an existing effect:\n\n{current}\n\nChange it as follows and keep the "
            f"rest as it is:\n\n{wish}"
        )

    def repair(self, error: str) -> Reply:
        return self._ask(
            f"The effect does not work. Fix the cause and keep the style.\n\n{error[:4000]}"
        )

    def review(self, stills: list[tuple[str, str]], findings: list[str]) -> Reply:
        """Shows the model its effect. Stills are (caption, base64 JPEG)."""
        content: list[dict[str, Any]] = []
        for caption, data in stills:
            content.append({"type": "text", "text": caption})
            source = {"type": "base64", "media_type": "image/jpeg", "data": data}
            content.append({"type": "image", "source": source})
        measured = "\n".join(f"- {item}" for item in findings) or "- nothing unusual"
        content.append(
            {
                "type": "text",
                "text": "These are frames of your effect in the running app, above a test cover "
                f"image. Measurements:\n{measured}\n\nImprove the effect if the measurements show "
                "a problem, or if the picture is empty, washed out, broken or does not show the "
                "requested style. Otherwise leave it as it is.",
            }
        )
        return self._ask(content)

    def _ask(self, content: str | list[dict[str, Any]]) -> Reply:
        messages = [*self.messages, {"role": "user", "content": content}]
        message, data = _ask_json(
            self.client, SYSTEM_PROMPT, messages, REPLY_SCHEMA, self.on_usage
        )
        self.messages = [*messages, {"role": "assistant", "content": message.content}]
        raw = data["effect"]
        if raw is None:
            return Reply(data["comment"], None, [])
        return Reply(data["comment"], to_frontend(raw, self.effect_id), find_problems(raw))


def propose_directions(
    client: anthropic.Anthropic,
    wish: str,
    count: int,
    on_usage: Callable[[dict[str, int]], None],
) -> list[str]:
    """Several clearly different ideas, so that variants do not all look the same."""
    messages = [{"role": "user", "content": f"Number of directions: {count}\n\nWish: {wish}"}]
    _, data = _ask_json(client, _DIRECTIONS_PROMPT, messages, _DIRECTIONS_SCHEMA, on_usage)
    if len(data["directions"]) < count:
        raise AiError("No usable answer: too few directions")
    return data["directions"][:count]


def _ask_json(
    client: anthropic.Anthropic,
    system: str,
    messages: list[dict[str, Any]],
    schema: dict[str, Any],
    on_usage: Callable[[dict[str, int]], None],
) -> tuple[Any, dict[str, Any]]:
    with client.messages.stream(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=messages,
        cache_control={"type": "ephemeral"},
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}},
    ) as stream:
        message = stream.get_final_message()
    on_usage({name: getattr(message.usage, name) or 0 for name in PRICES})
    if message.stop_reason != "end_turn":
        raise AiError(f"No usable answer: {message.stop_reason}")
    text = next((b.text for b in reversed(message.content) if b.type == "text"), "")
    try:
        return message, json.loads(text)
    except json.JSONDecodeError as exc:
        raise AiError("No usable answer: invalid JSON") from exc


def call_cost(usage: dict[str, int]) -> float:
    return sum(usage[name] * price for name, price in PRICES.items())


def to_frontend(raw: dict[str, Any], effect_id: str) -> dict[str, Any]:
    params = {}
    for param in raw["params"]:
        entry = {key: param[key] for key in ("label", "min", "max", "value")}
        if param["mod_source"] is not None:
            entry["mod"] = {"source": param["mod_source"], "amount": param["mod_amount"]}
        params[param["name"]] = entry
    return {
        "id": effect_id,
        "name": raw["name"],
        "type": "fullscreen",
        "blend": raw["blend"],
        "historySeconds": raw["history_seconds"],
        "palette": raw["palette"],
        "params": params,
        "shader": raw["shader"],
    }


def from_frontend(effect: dict[str, Any]) -> dict[str, Any]:
    """The opposite of to_frontend."""
    params = []
    for name, param in effect["params"].items():
        mod = param.get("mod") or {"source": None, "amount": 0}
        entry = {key: param[key] for key in ("label", "min", "max", "value")}
        entry |= {"mod_source": mod["source"], "mod_amount": mod["amount"]}
        params.append({"name": name, **entry})
    return {
        "name": effect["name"],
        "blend": effect["blend"],
        "history_seconds": effect["historySeconds"],
        "palette": effect["palette"],
        "params": params,
        "shader": effect["shader"],
    }


def find_problems(raw: dict[str, Any]) -> list[str]:
    """Contract violations that the JSON schema and the GLSL compiler do not catch."""
    code = re.sub(r"//[^\n]*|/\*.*?\*/", " ", raw["shader"], flags=re.DOTALL)
    problems = []
    if not re.search(r"\bvec4\s+effect\s*\(", code):
        problems.append("The shader has no function vec4 effect(vec2 uv).")
    if re.search(r"\bvoid\s+main\s*\(|#\s*(version|extension)\b", code):
        problems.append("main(), #version and #extension are added by the app; remove them.")
    if re.search(r"\b(while|do)\b", code):
        problems.append("while and do loops are not allowed; use for with constant bounds.")
    if len(raw["palette"]) != 5 or not all(
        re.fullmatch(r"#[0-9a-fA-F]{6}", color) for color in raw["palette"]
    ):
        problems.append("palette needs exactly five colours written as #rrggbb.")

    names = [param["name"] for param in raw["params"]]
    if len(set(names)) != len(names) or not all(
        re.fullmatch(r"[a-z][a-z0-9_]*", name) for name in names
    ):
        problems.append("Slider names must be unique and match [a-z][a-z0-9_]*.")
    problems += [
        f"Slider {param['name']} needs min < max and a value between them."
        for param in raw["params"]
        if not param["min"] <= param["value"] <= param["max"] or param["min"] == param["max"]
    ]
    used = set(re.findall(r"\bp_(\w+)", _uniform_declarations(code)))
    if used != set(names):
        problems.append(
            f"The shader declares the slider uniforms {sorted(used)}, "
            f"but params lists {sorted(names)}. They must be the same."
        )

    history = raw["history_seconds"]
    if not 0 <= history <= 15:
        problems.append("history_seconds must be between 0 and 15.")
    if bool(re.search(r"\bu_prev\b", code)) != (history > 0):
        problems.append("history_seconds must be above 0 exactly when the shader reads u_prev.")
    return problems


def _uniform_declarations(code: str) -> str:
    return "\n".join(re.findall(r"\buniform\b[^;]*;", code))
