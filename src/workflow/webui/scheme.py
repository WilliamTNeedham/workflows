# docs/webui/scheme.md
import mimetypes
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QUrl
from PySide6.QtWebEngineCore import QWebEngineUrlRequestJob, QWebEngineUrlScheme, QWebEngineUrlSchemeHandler

SCHEME = "workflow-app"
HOST = "app"
INDEX = "index.html"
STATIC: Path = Path(__file__).resolve().parent / "static"
FALLBACK_TYPE = "application/octet-stream"
TYPES: dict[str, str] = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".html": "text/html",
    ".svg": "image/svg+xml",
    ".json": "application/json",
    ".woff2": "font/woff2",
}


def register() -> None:
    scheme = QWebEngineUrlScheme(SCHEME.encode("ascii"))
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    scheme.setFlags(
        QWebEngineUrlScheme.Flag.SecureScheme
        | QWebEngineUrlScheme.Flag.LocalAccessAllowed
        | QWebEngineUrlScheme.Flag.CorsEnabled
        | QWebEngineUrlScheme.Flag.FetchApiAllowed
    )
    QWebEngineUrlScheme.registerScheme(scheme)


def home() -> QUrl:
    return QUrl(SCHEME + "://" + HOST + "/" + INDEX)


def built() -> bool:
    return (STATIC / INDEX).is_file()


def locate(url: QUrl, root: Path = STATIC) -> Path | None:
    name = url.path().lstrip("/") or INDEX
    candidate = (root / name).resolve()
    if candidate.is_file() and candidate.is_relative_to(root.resolve()):
        return candidate
    return None


def content_type(path: Path) -> str:
    return TYPES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or FALLBACK_TYPE


class StaticHandler(QWebEngineUrlSchemeHandler):
    def __init__(self, root: Path = STATIC) -> None:
        super().__init__()
        self.root = root

    def requestStarted(self, job: QWebEngineUrlRequestJob) -> None:
        path = locate(job.requestUrl(), self.root)
        if path is None:
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        buffer = QBuffer(job)
        buffer.setData(QByteArray(path.read_bytes()))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(QByteArray(content_type(path).encode("ascii")), buffer)
