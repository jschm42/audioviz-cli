"""What the About dialog shows of the server: the version and the Python packages in use."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, metadata
from typing import TYPE_CHECKING

from pydantic import BaseModel

from clipweaver import __version__

if TYPE_CHECKING:
    from importlib.metadata import PackageMetadata

# All dependencies in pyproject.toml, a test compares them.
PACKAGES = (
    "anthropic",
    "fastapi",
    "faster-whisper",
    "jsonschema",
    "numpy",
    "openai",
    "python-dotenv",
    "uvicorn",
)


class Package(BaseModel):
    name: str
    version: str
    license: str
    url: str


class About(BaseModel):
    version: str
    packages: list[Package]


def _license(info: PackageMetadata) -> str:
    if expression := info.get("License-Expression"):
        return expression
    # Some packages put the whole license text here.
    text = info.get("License", "")
    if text and "\n" not in text:
        return text
    classifiers = info.get_all("Classifier") or []
    names = [entry.split(" :: ")[-1] for entry in classifiers if entry.startswith("License")]
    return ", ".join(names) or "see project page"


def _url(name: str, info: PackageMetadata) -> str:
    links = dict(entry.split(", ", 1) for entry in info.get_all("Project-URL") or [])
    links = {label.lower(): url for label, url in links.items()}
    known = links.get("homepage") or info.get("Home-page") or links.get("source")
    return known or f"https://pypi.org/project/{name}/"


def about() -> About:
    packages = []
    for name in PACKAGES:
        try:
            info = metadata(name)
        except PackageNotFoundError:
            continue  # Speech recognition is optional.
        packages.append(
            Package(
                name=name, version=info["Version"], license=_license(info), url=_url(name, info)
            )
        )
    return About(version=__version__, packages=packages)
