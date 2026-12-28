"""The door for phones and other computers on the same Wi-Fi. It is closed until the owner opens it.

It is encrypted with a certificate that this computer makes for itself. No company vouches for it,
so a browser warns the first time. Without encryption, anybody on the Wi-Fi could read passwords.
"""

import ipaddress
import logging
import os
import platform
import socket
import sys
import threading
from datetime import timedelta
from pathlib import Path
from typing import Any

import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import HTTPConnection
from starlette.responses import PlainTextResponse
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.access.rules import AWAY, from_our_page
from app.config import HOW_TO_REPAIR
from app.models import utc_now

logger = logging.getLogger(__name__)
PAGES = ("/", "/remote", "/pastor")
CERTIFICATE_DAYS = 825


def our_names() -> set[str]:
    name = platform.node().lower()
    return {name, f"{name}.local"} - {"", ".local"}


def addresses() -> list[str]:
    """This computer's numbers on its networks. The likeliest one for the Wi-Fi comes first."""
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # sends nothing, only asks which network would be used
            found.append(probe.getsockname()[0])
        except OSError:
            pass  # not connected to any network
    try:
        found += [info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, 2)]
    except OSError:
        pass
    return [
        address
        for address in dict.fromkeys(found)
        if (number := ipaddress.ip_address(address)).is_private
        and not number.is_loopback
        and not number.is_link_local
    ]


def certificate(file: Path) -> Path:
    """Makes the certificate the first time, and again before it is too old."""
    try:
        old = x509.load_pem_x509_certificate(file.read_bytes())
        if old.not_valid_after_utc > utc_now() + timedelta(days=30):
            return file
    except (OSError, ValueError):
        pass
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "SautiNexa on this church's Wi-Fi")])
    names = [x509.DNSName(one) for one in sorted(our_names()) if one.isascii()]
    names += [x509.IPAddress(ipaddress.ip_address(one)) for one in addresses()]
    made = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(utc_now() - timedelta(days=1))  # a phone's clock can be a little behind
        .not_valid_after(utc_now() + timedelta(days=CERTIFICATE_DAYS))
        .add_extension(x509.SubjectAlternativeName(names or [x509.DNSName("sautinexa")]), False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
        .sign(key, hashes.SHA256())
    )
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_suffix(".part")
    part.unlink(missing_ok=True)
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        out.write(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        out.write(made.public_bytes(serialization.Encoding.PEM))
    part.replace(file)
    return file


class HostCheck(TrustedHostMiddleware):
    """On this computer, only its own name is answered. The door checks the others by itself."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get(AWAY):
            await self.app(scope, receive, send)
        else:
            await super().__call__(scope, receive, send)


class Porch:
    """Everything that comes in through the door passes here first."""

    def __init__(self, app: ASGIApp, dashboard: Path) -> None:
        self._app = app
        self._dashboard = dashboard
        self._files = StaticFiles(directory=dashboard, check_dir=False)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope = {**scope, AWAY: True}
        host = Headers(scope=scope).get("host", "")
        if refused := self._refusal(scope, host):
            if scope["type"] == "websocket":
                await receive()
                await send({"type": "websocket.close", "code": 1008, "reason": refused})
            else:
                await PlainTextResponse(refused, 403)(scope, receive, send)
            return

        async def careful(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Content-Security-Policy"] = (
                    "default-src 'self'; img-src 'self' data: blob:; "
                    "style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; "
                    f"form-action 'self'; frame-ancestors 'none'; connect-src 'self' wss://{host}"
                )
                if "cache-control" not in headers:
                    headers["Cache-Control"] = "no-store"
            await send(message)

        if scope["type"] == "websocket" or scope["path"].startswith("/api/"):
            await self._app(scope, receive, careful)
            return
        path = "index.html" if scope["path"] in PAGES else scope["path"].lstrip("/")
        try:
            response: Any = await self._files.get_response(path, scope)
        except HTTPException as error:
            response = PlainTextResponse("This page does not exist.", error.status_code)
        await response(scope, receive, careful)

    @staticmethod
    def _refusal(scope: Scope, host: str) -> str:
        name = host.rpartition(":")[0] if ":" in host else host
        try:
            ipaddress.IPv4Address(name)
        except ValueError:
            # Another website could point its own name at this computer.
            if name.lower() not in our_names():
                return "Use the address that SautiNexa shows."
        changes = scope["type"] == "websocket" or scope["method"] not in ("GET", "HEAD")
        if changes and not from_our_page(HTTPConnection(scope)):
            return "This came from another website."
        return ""


class Door:
    """Runs in its own thread, beside the server that only this computer can reach."""

    def __init__(self, app: ASGIApp, dashboard: Path, certificate_file: Path, port: int) -> None:
        self._porch = Porch(app, dashboard)
        self._dashboard = dashboard
        self._certificate = certificate_file
        self.port = port
        self.problem = ""
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    @property
    def is_open(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def open(self) -> None:
        with self._lock:
            if self.is_open:
                return
            self.problem = ""
            if not (self._dashboard / "index.html").is_file():
                self.problem = (
                    f"The page for phones is missing. Close SautiNexa and {HOW_TO_REPAIR}."
                )
                return
            listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                if sys.platform != "win32":  # on Windows this would let two programs share a port
                    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                listener.bind(("0.0.0.0", self.port))
                listener.listen(100)
                pem = str(certificate(self._certificate))
            except OSError as error:
                listener.close()
                logger.warning("The connection for phones could not start: %s", error)
                self.problem = f"Another program uses port {self.port}, or Windows refused it."
                return
            self.port = listener.getsockname()[1]
            self._server = uvicorn.Server(
                uvicorn.Config(
                    self._porch,
                    ssl_certfile=pem,
                    ssl_keyfile=pem,
                    lifespan="off",  # the first server has started everything already
                    proxy_headers=False,  # nobody may pretend to have another address
                    server_header=False,
                    access_log=False,
                    log_config=None,
                    limit_concurrency=200,
                    timeout_graceful_shutdown=2,
                )
            )
            self._thread = threading.Thread(
                target=self._run, args=(self._server, listener), name="wifi-door", daemon=True
            )
            self._thread.start()

    def _run(self, server: uvicorn.Server, listener: socket.socket) -> None:
        try:
            server.run(sockets=[listener])
        except (Exception, SystemExit):
            logger.exception("The connection for phones stopped")
            self.problem = "The connection for phones stopped. The reason is in the black window."
        finally:
            listener.close()

    def close(self) -> None:
        with self._lock:
            if self._server and self._thread:
                self._server.should_exit = True
                self._thread.join(timeout=8)
            self._server = self._thread = None
            self.problem = ""
