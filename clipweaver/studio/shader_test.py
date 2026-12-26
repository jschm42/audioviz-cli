"""Measures how well Claude writes effects: hit rate, corrections and cost of 20 styles.

Run: python -m clipweaver.studio.shader_test song.wav
The browser page that opens compiles, measures and photographs every shader.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import threading
import webbrowser
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import anthropic
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from clipweaver.app_config import load_app_config
from clipweaver.studio.ai import EffectWriter, Reply
from clipweaver.studio.budget import Budget
from clipweaver.studio.media import Media, song_info
from clipweaver.studio.models import CLAUDE, ClaudeModel
from clipweaver.studio.projects import write_json
from clipweaver.studio.server import (
    STATIC_DIR,
    RepairBody,
    ReviewBody,
    add_static_files,
    analysis_bytes,
    base_app,
    check_fps,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from clipweaver.studio.models import OnUsage

STYLES = {
    "polarlicht": "Ruhige Polarlichter über einem verschneiten Bergkamm, die mit der Musik atmen",
    "vhs": "Kaputte VHS-Kassette der 80er: Das Cover flimmert, reißt und verschiebt sich im Takt",
    "fluessiges-gold": "Flüssiges Gold, das zäh fließt und bei Bass Wellen schlägt",
    "synthwave": "Synthwave-Landschaft mit Neongitter, Sonne am Horizont und Bergen aus dem Spektrum",
    "aquarell": "Aquarellfarben, die auf nassem Papier ineinanderlaufen",
    "tunnel": "Endloser Flug durch einen Tunnel aus glühenden Ringen, Techno, hart und dunkel",
    "gluehwuermchen": "Glühwürmchen in einer Sommernacht über einer Wiese, zärtlich und langsam",
    "kaleidoskop": "Psychedelisches Kaleidoskop der 70er in Orange, Braun und Türkis",
    "scherenschnitt": "Scherenschnitt aus schwarzem Papier: ein Wald in Schichten, der sich im Wind wiegt",
    "glitch": "Digitaler Datenfehler: Blöcke, Pixelsortierung und Farbkanäle, die auseinanderfallen",
    "lavalampe": "Lavalampe mit weichen, verschmelzenden Blasen in Pastellfarben",
    "sternenfeld": "Tiefer Weltraum mit Nebel und Sternen, die bei jedem Beat kurz nach vorn ziehen",
    "bauhaus": "Bauhaus-Plakat: Kreise, Balken und Dreiecke in Grundfarben, die im Rhythmus umbauen",
    "rauch": "Schwerer grauer Rauch in einem Lichtkegel, düster, für einen langsamen Trap-Beat",
    "regenscheibe": "Regentropfen laufen eine Fensterscheibe hinunter und verzerren das Cover dahinter",
    "mosaik": "Goldenes Jugendstil-Mosaik, dessen Steine zum Klang aufleuchten",
    "tuschezeichnung": "Japanische Tuschezeichnung: Berge im Nebel, Pinselstriche wachsen mit der Melodie",
    "plasma-kugel": "Plasmakugel, deren Blitze der Wellenform folgen",
    "ozean": "Nächtlicher Ozean von oben, biolumineszente Wellen folgen den Mitten",
    "halbton": "Comic im Halbtondruck: das Cover als grobe Punkte, die mit der Lautstärke wachsen",
}


@dataclass
class Record:
    """What happened to one style. The browser fills in everything it measured."""

    id: str
    status: str  # works, unusable (never ran) or no_answer
    first_try: bool = False
    repairs: int = 0
    first_error: str = ""
    review: str = ""  # kept, changed, change_broke or failed
    findings_before: list[str] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    comment: str = ""
    gpu: str = ""


class ResultBody(BaseModel):
    record: Record
    effect: dict[str, Any] | None
    stills: list[tuple[str, str]]


class ShaderTest:
    def __init__(self, client: anthropic.Anthropic, out_dir: Path, max_cost: float) -> None:
        self.model = ClaudeModel(client)
        self.out_dir = out_dir
        self.budget = Budget(lambda: out_dir / "calls.jsonl", max_cost)
        self.writers: dict[str, EffectWriter] = {}
        self._lock = threading.Lock()
        (out_dir / "effects").mkdir(parents=True, exist_ok=True)

    def records(self) -> list[Record]:
        files = (self.out_dir / style / "result.json" for style in STYLES)
        return [Record(**json.loads(f.read_text(encoding="utf-8"))) for f in files if f.exists()]

    def start(self, style: str) -> dict[str, Any]:
        writer = EffectWriter(self.model, style, on_usage=lambda usage, cost: None)
        self.writers[style] = writer
        return self.ask(style, "write", lambda: writer.write(STYLES[style]))

    def ask(self, style: str, kind: str, call: Callable[[], Reply]) -> dict[str, Any]:
        def run(remember: OnUsage) -> Reply:
            self.writers[style].on_usage = remember
            return call()

        reply = asdict(self.budget.run(self.model, {"style": style, "kind": kind}, run))
        folder = self.out_dir / style
        folder.mkdir(exist_ok=True)
        number = len(list(folder.glob("reply-*.json"))) + 1
        write_json(folder / f"reply-{number}-{kind}.json", reply)
        return reply

    def save(self, record: Record, effect: dict | None, stills: list[tuple[str, str]]) -> None:
        folder = self.out_dir / record.id
        folder.mkdir(exist_ok=True)
        for index, (_, data) in enumerate(stills, 1):
            (folder / f"still-{index}.jpg").write_bytes(base64.b64decode(data))
        if effect is not None:
            write_json(self.out_dir / "effects" / f"{record.id}.json", effect)
        write_json(folder / "result.json", asdict(record))
        with self._lock:
            report = build_report(self.records(), self.budget.calls())
            (self.out_dir / "report.md").write_text(report, encoding="utf-8")


def build_report(records: list[Record], calls: list[dict[str, Any]]) -> str:
    total = len(records)
    works = [r for r in records if r.status == "works"]
    counts = {
        "Lief auf Anhieb": sum(r.first_try for r in records),
        "Lief nach höchstens zwei Korrekturen": len(works),
        "Lief und Messwerte unauffällig": sum(not r.findings for r in works),
        "Nach der Sichtprüfung geändert": sum(r.review == "changed" for r in works),
    }
    # Calls for styles that are not finished yet must not raise the average.
    done = {r.id for r in records}
    cost = sum(call["cost"] for call in calls if call["style"] in done)
    lines = [f"# KI-Shader-Test, {CLAUDE}", "", "| Messung | Ergebnis |", "|---|---|"]
    lines += [f"| {name} | {count} von {total} |" for name, count in counts.items()]
    lines += [
        f"| Kosten je Effekt | {cost / max(total, 1):.3f} $ |",
        f"| Kosten insgesamt | {sum(call['cost'] for call in calls):.2f} $ |",
        "",
        "| Art des Aufrufs | Anzahl | Kosten im Schnitt | Dauer im Schnitt |",
        "|---|---|---|---|",
    ]
    for kind, label in (
        ("write", "Schreiben"),
        ("repair", "Korrektur"),
        ("review", "Sichtprüfung"),
    ):
        chosen = [call for call in calls if call["kind"] == kind]
        if chosen:
            average = sum(call["cost"] for call in chosen) / len(chosen)
            seconds = sum(call["seconds"] for call in chosen) / len(chosen)
            lines.append(f"| {label} | {len(chosen)} | {average:.3f} $ | {seconds:.0f} s |")
    lines += [
        "",
        "| Stil | Ergebnis | Korrekturen | Auffällig | ms je Bild (1080p) |",
        "|---|---|---|---|---|",
    ]
    names = {"works": "läuft", "unusable": "läuft nicht", "no_answer": "keine Antwort"}
    for r in records:
        time_ms = f"{r.metrics['ms']:.1f}" if "ms" in r.metrics else "–"
        findings = " ".join(r.findings) or "–"
        lines.append(f"| {r.id} | {names[r.status]} | {r.repairs} | {findings} | {time_ms} |")
    return "\n".join(lines) + "\n"


def _check_style(style: str) -> None:
    if style not in STYLES:
        raise HTTPException(404, "Unknown style")


def create_test_app(test: ShaderTest, audio: Path, media: Media) -> FastAPI:
    app = base_app()
    _add_test_routes(app, test)

    @app.get("/api/song")
    def song(fps: int = 30) -> dict:
        check_fps(fps)
        return song_info(media.analysis(audio, fps, test.out_dir))

    @app.get("/api/song/analysis")
    def analysis(fps: int = 30) -> Response:
        check_fps(fps)
        return analysis_bytes(media.analysis(audio, fps, test.out_dir))

    add_static_files(app)
    return app


def _add_test_routes(app: FastAPI, test: ShaderTest) -> None:
    _add_ai_routes(app, test)

    @app.get("/api/shader-test")
    def status() -> dict:
        done = {record.id: asdict(record) for record in test.records()}
        styles = [
            {"id": key, "prompt": text, "done": done.get(key)} for key, text in STYLES.items()
        ]
        return {"styles": styles, "spent": test.budget.spent(), "maxCost": test.budget.max_cost}

    @app.get("/api/shader-test/{style}/still/{number}")
    def still(style: str, number: int) -> FileResponse:
        _check_style(style)
        path = test.out_dir / style / f"still-{number}.jpg"
        if not path.is_file():
            raise HTTPException(404, "No picture")
        return FileResponse(path)

    @app.post("/api/shader-test/{style}/result")
    def result(style: str, body: ResultBody) -> dict:
        _check_style(style)
        if body.record.id != style:
            raise HTTPException(400, "Record belongs to another style")
        test.save(body.record, body.effect, body.stills)
        return {"spent": test.budget.spent()}


def _add_ai_routes(app: FastAPI, test: ShaderTest) -> None:
    def writer(style: str) -> EffectWriter:
        if style not in test.writers:
            raise HTTPException(404, "Unknown style")
        return test.writers[style]

    @app.post("/api/shader-test/{style}/write")
    def write(style: str) -> dict:
        _check_style(style)
        return test.start(style)

    @app.post("/api/shader-test/{style}/repair")
    def repair(style: str, body: RepairBody) -> dict:
        chat = writer(style)
        return test.ask(style, "repair", lambda: chat.repair(body.error))

    @app.post("/api/shader-test/{style}/review")
    def review(style: str, body: ReviewBody) -> dict:
        chat = writer(style)
        return test.ask(style, "review", lambda: chat.review(body.stills, body.findings))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("audio", type=Path, help="Song the effects are measured with; stays local")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("shader-test"),
        help="Result folder; a second run continues there",
    )
    parser.add_argument(
        "--max-cost", type=float, default=6.0, help="Stop before this many dollars (default: 6)"
    )
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser")
    args = parser.parse_args()

    if not args.audio.is_file():
        parser.error(f"audio does not exist: {args.audio}")
    if not (STATIC_DIR / "shader-test.html").is_file():
        parser.error("Frontend is not built. Run: cd frontend && npm install && npm run build")
    client = anthropic.Anthropic()
    try:
        client.models.retrieve(CLAUDE)  # free; fails early without a valid sign-in
    except (TypeError, anthropic.APIError) as exc:
        sys.exit(f"No access to {CLAUDE}: {exc}\nSet ANTHROPIC_API_KEY or run: ant auth login")

    test = ShaderTest(client, args.out.resolve(), args.max_cost)
    url = f"http://127.0.0.1:{args.port}/shader-test.html"
    print(
        f"Shader test: {url}\nResults: {test.out_dir}\nLimit: {args.max_cost:.2f} $, spent: {test.budget.spent():.2f} $"
    )
    app = create_test_app(test, args.audio.resolve(), Media(load_app_config().ffmpeg))
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
