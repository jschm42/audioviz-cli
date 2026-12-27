"""Local HTTP server for the studio: projects, media, exports and settings."""

from __future__ import annotations

import contextlib
import shutil
import tempfile
import threading
import uuid
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import anthropic
import openai
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from clipweaver.make_ass import AssgenError
from clipweaver.studio.about import about
from clipweaver.studio.access import STUDIO_HOST, access_token, check_access, public_host
from clipweaver.studio.ai import EffectWriter, propose_directions
from clipweaver.studio.analysis import AnalysisError
from clipweaver.studio.budget import BudgetError
from clipweaver.studio.legacy import find_configs, import_config
from clipweaver.studio.library import LibraryEntry  # noqa: TC001 - FastAPI reads it
from clipweaver.studio.listen import available_models
from clipweaver.studio.loopback import open_sockets
from clipweaver.studio.lyrics import import_lyrics, timed_lines
from clipweaver.studio.media import song_info
from clipweaver.studio.models import AiError
from clipweaver.studio.profiles import Profile, ProfileBody  # noqa: TC001 - FastAPI reads it
from clipweaver.studio.project_profiles import (  # noqa: TC001 - FastAPI reads them
    ProjectProfile,
    ProjectProfileBody,
)
from clipweaver.studio.projects import (
    FILE_TYPES,
    Effect,
    Project,
    ProjectError,
    slugify,
    unused_path,
)
from clipweaver.studio.providers import AccessError, ProviderBody  # noqa: TC001 - FastAPI reads it
from clipweaver.studio.settings import SettingsBody, Studio  # noqa: TC001 - FastAPI reads it

if TYPE_CHECKING:
    from clipweaver.studio.analysis import Analysis

STATIC_DIR = Path(__file__).parent / "static"
LOOPBACK = {"127.0.0.1", "localhost"}
LOCAL_HOSTS = LOOPBACK | {STUDIO_HOST}
MAX_CHUNK_BYTES = 64 * 1024 * 1024
ALLOWED_FPS = (24, 25, 30, 50, 60)
MAX_SESSIONS = 100
# 424 tells the browser that the model answered, but not usably.
ERROR_CODES: dict[type[Exception], int] = {
    ProjectError: 400,
    AssgenError: 400,
    AnalysisError: 400,
    BudgetError: 402,
    AccessError: 409,
    AiError: 424,
}


class NewProject(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    profile: str | None = None  # id of the project profile to start from


class ImportBody(BaseModel):
    path: str


class LibraryFile(BaseModel):
    kind: str
    name: str


class LyricsBody(BaseModel):
    text: str = Field(max_length=100_000)
    duration: float = Field(gt=0)


class LyricsFile(BaseModel):
    name: str
    content: str


class AlignBody(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)
    model: str = "small"
    language: str | None = Field(None, pattern=r"^[a-z]{2,3}$")  # None: found out from the song


class KeyBody(BaseModel):
    key: str = Field(min_length=1, max_length=1000)


class ActiveBody(BaseModel):
    id: str


class DirectionsBody(BaseModel):
    wish: str = Field(min_length=3, max_length=4000)
    count: int = Field(ge=2, le=4)


class EffectBody(BaseModel):
    wish: str = Field(min_length=3, max_length=6000)
    effect: Effect | None = None  # set to change an existing effect


class RepairBody(BaseModel):
    error: str


class ReviewBody(BaseModel):
    stills: list[tuple[str, str]]  # caption, base64 JPEG
    findings: list[str]


def _is_local(netloc: str) -> bool:
    return urlsplit(f"//{netloc}").hostname in LOCAL_HOSTS


def base_app(token: str | None = None, public: str | None = None) -> FastAPI:
    """An app that only answers this computer and turns known errors into messages.

    `public` is the host of a reverse proxy with HTTPS that may pass requests on.
    The Host header can be forged, so a server that others can reach needs a token as well.
    """
    app = FastAPI(title="ClipWeaver Studio", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def only_local(request: Request, call_next):
        # Stops other websites from reaching this server (CSRF, DNS rebinding), also those
        # that another program serves on this computer: the settings name programs to run.
        origin = request.headers.get("origin")
        host = request.headers.get("host", "")
        is_public = bool(token and public) and host.lower() == public
        own = f"https://{public}" if is_public else f"http://{host}"
        if not (is_public or _is_local(host)) or origin not in (None, own):
            return JSONResponse({"detail": "Only local access is allowed"}, status_code=403)
        if token and (denied := check_access(request, token, is_public)):
            return denied
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    for error, code in ERROR_CODES.items():
        app.add_exception_handler(
            error,
            lambda _, exc, code=code: JSONResponse({"detail": str(exc)}, status_code=code),
        )
    for error, name in ((anthropic.APIError, "Claude API"), (openai.APIError, "AI provider")):
        app.add_exception_handler(
            error,
            lambda _, exc, name=name: JSONResponse(
                {"detail": f"{name}: {exc.message}"}, status_code=502
            ),
        )
    return app


def add_static_files(app: FastAPI) -> None:
    """Comes last, because it matches every path."""
    if STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True))


def create_app(
    studio: Studio, work_dir: Path, token: str | None = None, public: str | None = None
) -> FastAPI:
    app = base_app(token, public)
    _add_project_routes(app, studio)
    _add_media_routes(app, studio)
    _add_export_routes(app, studio, work_dir)
    _add_lyrics_routes(app)
    _add_align_routes(app, studio)
    _add_settings_routes(app, studio)
    _add_admin_routes(app, studio)
    _add_library_routes(app, studio)
    _add_profile_routes(app, studio)
    _add_project_profile_routes(app, studio)
    _add_ai_routes(app, studio)
    app.get("/api/about")(about)
    add_static_files(app)
    return app


def check_fps(fps: int) -> None:
    if fps not in ALLOWED_FPS:
        raise HTTPException(400, f"fps must be one of {ALLOWED_FPS}")


def analysis_bytes(analysis: Analysis) -> Response:
    data = analysis.frames.astype("<f4").tobytes()
    return Response(data, media_type="application/octet-stream")


async def _read_chunk(request: Request) -> bytes:
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MAX_CHUNK_BYTES:
            raise HTTPException(413, "Chunk too large")
    return bytes(data)


def _add_project_routes(app: FastAPI, studio: Studio) -> None:
    @app.get("/api/projects")
    def list_projects() -> list[dict]:
        return studio.store.list()

    @app.post("/api/projects")
    def create_project(body: NewProject) -> dict:
        if body.profile:
            return {"id": studio.project_profiles.create_project(body.profile, body.title)}
        return {"id": studio.store.create(Project(title=body.title))}

    @app.get("/api/configs")
    def list_configs() -> list[str]:
        return find_configs(studio.store.root)

    @app.post("/api/projects/import")
    def import_project(body: ImportBody) -> dict:
        path = Path(body.path.strip().strip('"'))
        project_id, warnings = import_config(studio.store, path, studio.app_config)
        return {"id": project_id, "warnings": warnings}

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str) -> Project:
        return studio.store.load(project_id)

    @app.put("/api/projects/{project_id}")
    def save_project(project_id: str, project: Project) -> dict:
        studio.store.save(project_id, project)
        return {"saved": True}

    @app.post("/api/projects/{project_id}/duplicate")
    def duplicate_project(project_id: str) -> dict:
        return {"id": studio.store.duplicate(project_id)}

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: str) -> dict:
        return {"movedTo": str(studio.store.trash(project_id))}


def _add_media_routes(app: FastAPI, studio: Studio) -> None:
    def song(project_id: str) -> tuple[Project, Path, Path]:
        project = studio.store.load(project_id)
        if project.audio is None:
            raise ProjectError("The project has no song yet.")
        cache = studio.store.folder(project_id) / "cache"
        return project, studio.store.file(project_id, project.audio), cache

    @app.get("/api/projects/{project_id}/files/{path:path}")
    def get_file(project_id: str, path: str) -> FileResponse:
        return FileResponse(studio.store.file(project_id, path))

    @app.put("/api/projects/{project_id}/upload/{kind}")
    async def upload(project_id: str, kind: str, name: str, request: Request) -> dict:
        target = studio.store.new_asset(project_id, kind, name)
        partial = target.with_name(f".{uuid.uuid4().hex}.partial")
        try:
            with partial.open("wb") as handle:
                async for part in request.stream():
                    handle.write(part)
            if partial.stat().st_size == 0:
                raise ProjectError(f"{name} is empty.")
            partial.rename(target)
        finally:
            partial.unlink(missing_ok=True)
        return {"path": f"assets/{target.name}"}

    def shared_folder(kind: str) -> Path | None:
        config = studio.app_config
        folders = {
            "background": config.cover_images_dir,
            "image": config.cover_images_dir,
            "font": config.ttf_fonts_dir,
        }
        return folders.get(kind)

    @app.get("/api/shared/{kind}")
    def list_shared(kind: str) -> list[str]:
        folder = shared_folder(kind)
        if folder is None or not folder.is_dir():
            return []
        files = (file for file in folder.iterdir() if file.suffix.lower() in FILE_TYPES[kind])
        return sorted((file.name for file in files), key=str.lower)

    @app.post("/api/projects/{project_id}/shared")
    def copy_shared(project_id: str, body: LibraryFile) -> dict:
        if body.name not in list_shared(body.kind):
            raise ProjectError(f"File not found: {body.name}")
        target = studio.store.new_asset(project_id, body.kind, body.name)
        shutil.copy2(shared_folder(body.kind) / body.name, target)
        return {"path": f"assets/{target.name}"}

    @app.put("/api/projects/{project_id}/thumbnail")
    async def save_thumbnail(project_id: str, request: Request) -> dict:
        cache = studio.store.folder(project_id) / "cache"
        cache.mkdir(exist_ok=True)
        (cache / "thumbnail.jpg").write_bytes(await _read_chunk(request))
        return {"saved": True}

    @app.get("/api/projects/{project_id}/song")
    def get_song(project_id: str, fps: int = 30) -> dict:
        check_fps(fps)
        _, audio, cache = song(project_id)
        return song_info(studio.media.analysis(audio, fps, cache))

    @app.get("/api/projects/{project_id}/analysis")
    def get_analysis(project_id: str, fps: int = 30) -> Response:
        check_fps(fps)
        _, audio, cache = song(project_id)
        return analysis_bytes(studio.media.analysis(audio, fps, cache))

    @app.post("/api/projects/{project_id}/master")
    def master(project_id: str) -> dict:
        project, audio, cache = song(project_id)
        return studio.media.master(project, audio, cache)


def _add_align_routes(app: FastAPI, studio: Studio) -> None:
    @app.get("/api/lyrics/models")
    def speech_models() -> dict:
        return available_models()

    @app.post("/api/projects/{project_id}/align")
    def start_alignment(project_id: str, body: AlignBody) -> dict:
        project = studio.store.load(project_id)
        if project.audio is None:
            raise ProjectError("The project has no song yet.")
        return studio.listener.start(
            project_id,
            studio.store.file(project_id, project.audio),
            studio.store.folder(project_id) / "cache",
            studio.app_config.ffmpeg,
            offset=project.lyrics.offset,
            **body.model_dump(),
        )

    @app.get("/api/projects/{project_id}/align")
    def alignment(project_id: str) -> dict:
        return studio.listener.status(project_id)

    @app.delete("/api/projects/{project_id}/align")
    def forget_alignment(project_id: str) -> dict:
        studio.listener.forget(project_id)
        return {"state": "none"}


def _add_export_routes(app: FastAPI, studio: Studio, work_dir: Path) -> None:
    exports: dict[str, tuple[Path, str]] = {}  # export id -> video without sound, project id

    def running(export_id: str) -> tuple[Path, str]:
        if export_id not in exports:
            raise HTTPException(404, "Unknown export")
        return exports[export_id]

    @app.get("/api/projects/{project_id}/exports")
    def list_exports(project_id: str) -> list[dict]:
        files = list((studio.store.folder(project_id) / "exports").glob("[!.]*.mp4"))
        files.sort(key=lambda file: file.stat().st_mtime, reverse=True)
        return [
            {
                "name": f.name,
                "path": str(f),
                "bytes": f.stat().st_size,
                "created": f.stat().st_mtime,
            }
            for f in files
        ]

    @app.delete("/api/projects/{project_id}/exports/{name}")
    def delete_export(project_id: str, name: str) -> dict:
        try:
            studio.store.file(project_id, f"exports/{name}").unlink()
        except OSError as exc:
            raise ProjectError(f"{name} is in use.") from exc
        return {"deleted": True}

    @app.post("/api/projects/{project_id}/exports")
    def start_export(project_id: str) -> dict:
        if studio.store.load(project_id).audio is None:
            raise ProjectError("The project has no song yet.")
        export_id = uuid.uuid4().hex
        path = work_dir / f"{export_id}.mp4"
        path.touch()
        exports[export_id] = (path, project_id)
        return {"id": export_id}

    @app.put("/api/exports/{export_id}/chunk")
    async def put_chunk(export_id: str, position: int, request: Request) -> dict:
        path, _ = running(export_id)
        # Chunks arrive in order; only already written bytes may be patched.
        if not 0 <= position <= path.stat().st_size:
            raise HTTPException(400, "Chunk position leaves a gap")
        data = await _read_chunk(request)
        with path.open("r+b") as handle:
            handle.seek(position)
            handle.write(data)
        return {"written": len(data)}

    @app.post("/api/exports/{export_id}/finish")
    def finish_export(export_id: str) -> dict:
        video, project_id = running(export_id)
        try:
            project = studio.store.load(project_id)
            folder = studio.store.folder(project_id)
            audio = studio.store.file(project_id, project.audio)
            if project.mastering_config().enabled:
                audio = folder / studio.media.master(project, audio, folder / "cache")["wav"]
            name = slugify(project.export.filename or project.title, "video")
            (folder / "exports").mkdir(exist_ok=True)
            output = unused_path(folder / "exports" / f"{name}.mp4")
            studio.media.mux(video, audio, output, project.export.audio_kbps)
        finally:
            video.unlink(missing_ok=True)
            exports.pop(export_id, None)
        return {"name": output.name, "path": str(output), "bytes": output.stat().st_size}

    @app.delete("/api/exports/{export_id}")
    def cancel_export(export_id: str) -> dict:
        path, _ = running(export_id)
        path.unlink(missing_ok=True)
        exports.pop(export_id, None)
        return {"cancelled": True}


def _add_lyrics_routes(app: FastAPI) -> None:
    @app.post("/api/lyrics/lines")
    def lyrics_lines(body: LyricsBody) -> dict:
        lines, synced = timed_lines(body.text, body.duration)
        return {"lines": lines, "synced": synced}

    @app.post("/api/lyrics/import")
    def lyrics_import(body: LyricsFile) -> dict:
        return {"text": import_lyrics(body.name, body.content)}


def _add_settings_routes(app: FastAPI, studio: Studio) -> None:
    @app.get("/api/settings")
    def get_settings() -> dict:
        return studio.settings()

    @app.put("/api/settings")
    def save_settings(body: SettingsBody) -> dict:
        studio.update(body)
        return studio.settings()


def _add_admin_routes(app: FastAPI, studio: Studio) -> None:
    providers = studio.providers

    @app.get("/api/admin")
    def overview() -> dict:
        return providers.overview()

    @app.put("/api/admin/active")
    def activate(body: ActiveBody) -> dict:
        providers.activate(body.id)
        return providers.overview()

    @app.post("/api/admin/providers")
    def add_provider(body: ProviderBody) -> dict:
        provider = providers.add(body)
        return {**providers.overview(), "added": provider.id}

    @app.put("/api/admin/providers/{provider_id}")
    def update_provider(provider_id: str, body: ProviderBody) -> dict:
        providers.update(provider_id, body)
        return providers.overview()

    @app.delete("/api/admin/providers/{provider_id}")
    def remove_provider(provider_id: str) -> dict:
        providers.remove(provider_id)
        return providers.overview()

    @app.put("/api/admin/providers/{provider_id}/key")
    def save_key(provider_id: str, body: KeyBody) -> dict:
        providers.store_key(provider_id, body.key)
        return providers.overview()

    @app.delete("/api/admin/providers/{provider_id}/key")
    def delete_key(provider_id: str) -> dict:
        providers.forget_key(provider_id)
        return providers.overview()

    @app.get("/api/admin/providers/{provider_id}/models")
    def list_models(provider_id: str) -> list[dict]:
        return providers.models(provider_id)

    @app.get("/api/admin/providers/{provider_id}/check")
    def check_provider(provider_id: str) -> dict:
        try:
            providers.check(providers.get(provider_id))
        except AccessError as exc:
            return {"ready": False, "message": str(exc)}
        return {"ready": True, "message": ""}


def _add_library_routes(app: FastAPI, studio: Studio) -> None:
    @app.get("/api/effects")
    def list_effects() -> list[LibraryEntry]:
        return studio.library.list()

    @app.post("/api/effects")
    def add_effect(data: dict[str, Any]) -> LibraryEntry:
        return studio.library.add_file(data)

    @app.delete("/api/effects/{effect_id}")
    def delete_effect(effect_id: str) -> dict:
        studio.library.remove(effect_id)
        return {"deleted": True}


def _add_profile_routes(app: FastAPI, studio: Studio) -> None:
    @app.get("/api/mastering/profiles")
    def list_profiles() -> list[Profile]:
        return studio.profiles.list()

    @app.post("/api/mastering/profiles")
    def save_profile(body: ProfileBody) -> Profile:
        return studio.profiles.save(body)

    @app.delete("/api/mastering/profiles/{profile_id}")
    def delete_profile(profile_id: str) -> dict:
        studio.profiles.remove(profile_id)
        return {"deleted": True}


def _add_project_profile_routes(app: FastAPI, studio: Studio) -> None:
    @app.get("/api/profiles")
    def list_project_profiles() -> list[ProjectProfile]:
        return studio.project_profiles.list()

    @app.post("/api/profiles")
    def save_project_profile(body: ProjectProfileBody) -> ProjectProfile:
        return studio.project_profiles.save(body)

    @app.delete("/api/profiles/{profile_id}")
    def delete_project_profile(profile_id: str) -> dict:
        studio.project_profiles.remove(profile_id)
        return {"deleted": True}


def _add_ai_routes(app: FastAPI, studio: Studio) -> None:
    writers: dict[str, EffectWriter] = {}

    @app.get("/api/ai")
    def ai_status() -> dict:
        provider = studio.providers.active()
        status = {
            "provider": provider.name,
            "model": provider.model,
            "images": True,
            "spent": studio.budget.spent(),
            "limit": studio.budget.max_cost,
        }
        try:
            studio.providers.check(provider)
            status["images"] = studio.providers.sees_images(provider)
        except AccessError as exc:
            return {**status, "ready": False, "message": str(exc)}
        return {**status, "ready": True, "message": ""}

    def ask(session: str, kind: str, call) -> dict:
        writer = writers.get(session)
        if writer is None:
            raise HTTPException(404, "Unknown session")

        cost = 0.0

        def run(remember):
            def on_usage(usage: dict[str, int], call_cost: float) -> None:
                nonlocal cost
                remember(usage, call_cost)
                cost = call_cost

            writer.on_usage = on_usage
            return call(writer)

        reply = studio.budget.run(writer.model, {"kind": kind}, run)
        return {
            "session": session,
            "comment": reply.comment,
            "effect": reply.effect,
            "problems": reply.problems,
            "cost": cost,
        }

    @app.post("/api/ai/directions")
    def directions(body: DirectionsBody) -> dict:
        model = studio.providers.model()
        return {
            "directions": studio.budget.run(
                model,
                {"kind": "directions"},
                lambda remember: propose_directions(model, body.wish, body.count, remember),
            )
        }

    @app.post("/api/ai/effects")
    def write(body: EffectBody) -> dict:
        model = studio.providers.model()
        session = uuid.uuid4().hex
        while len(writers) >= MAX_SESSIONS:
            writers.pop(next(iter(writers)))
        writers[session] = EffectWriter(model, session, on_usage=lambda usage, cost: None)
        if body.effect is None:
            return ask(session, "write", lambda writer: writer.write(body.wish))
        effect = body.effect.model_dump()
        return ask(session, "change", lambda writer: writer.change(effect, body.wish))

    @app.post("/api/ai/effects/{session}/repair")
    def repair(session: str, body: RepairBody) -> dict:
        return ask(session, "repair", lambda writer: writer.repair(body.error))

    @app.post("/api/ai/effects/{session}/review")
    def review(session: str, body: ReviewBody) -> dict:
        return ask(session, "review", lambda writer: writer.review(body.stills, body.findings))


def run_studio(
    studio: Studio,
    port: int = 8765,
    open_browser: bool = True,
    host: str = "127.0.0.1",
    public_url: str | None = None,
) -> None:
    public = public_host(public_url) if public_url else None
    # Behind a reverse proxy others can reach the studio too, whatever it listens on.
    token = None if host in LOOPBACK and not public else access_token(studio.config_path.parent)
    url = f"http://{STUDIO_HOST}:{port}/?token={token}" if token else f"http://127.0.0.1:{port}/"
    if not STATIC_DIR.is_dir():
        print("Frontend is not built. Run: cd frontend && npm install && npm run build")
    # Before the address is printed, so that nobody else can answer there.
    sockets = open_sockets(host, port) if token else None
    work_dir = Path(tempfile.mkdtemp(prefix="clipweaver-studio-"))
    print(f"Studio: {url}\nProjects: {studio.store.root}")
    if public:
        print(f"From other computers: https://{public}/?token={token}")
    if token:
        # Other users of this computer can see the arguments of the browser, so also the token.
        print("Open this address yourself. The browser does not start, to keep the token secret.")
    elif open_browser and STATIC_DIR.is_dir():
        threading.Timer(1.0, webbrowser.open, [url]).start()
    try:
        app = create_app(studio, work_dir, token, public)
        config = uvicorn.Config(app, host=host, port=port, log_level="warning")
        with contextlib.suppress(KeyboardInterrupt):
            uvicorn.Server(config).run(sockets=sockets)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
