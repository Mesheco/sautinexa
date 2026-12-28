"""Who may use each address of the API. An address that is not in the list is refused.

"here" means a browser on SautiNexa's own computer. Everything else comes over the Wi-Fi.
"""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, WebSocketException
from sqlalchemy.orm import Session
from starlette.requests import HTTPConnection

from app.access.accounts import Level, Visitor, find_visitor

AWAY = "sautinexa.away"  # set by the door for the Wi-Fi. No browser can set it.
HERE_PAGES = {"http://127.0.0.1:5173", "http://localhost:5173"}


@dataclass(frozen=True)
class Rule:
    need: Level | None  # None: anybody, also without signing in
    here_only: bool = False
    open_here: bool = False  # the projector window and OBS have nobody to sign in


CHURCH = "/api/churches/{church_id}"
SERVICE = f"{CHURCH}/services/{{service_id}}"
LESSON = f"{SERVICE}/lesson"
SCREEN = f"{CHURCH}/screen"
DESK = f"{CHURCH}/desk"
CLOUD = f"{CHURCH}/cloud"

RULES: dict[str, Rule] = {
    "GET /api/health": Rule(None),
    # Signing in
    "GET /api/session": Rule(None),
    "PUT /api/session": Rule(None),
    "DELETE /api/session": Rule(None),
    "PUT /api/session/phone": Rule(None),
    "PUT /api/session/owner": Rule(None, here_only=True),
    "PUT /api/session/password": Rule("operator"),
    # A phone that changes slides
    "GET /api/churches": Rule("remote"),
    f"GET {CHURCH}/services": Rule("remote"),
    f"GET {SERVICE}/scripture": Rule("remote"),  # only approved passages, below "approver"
    f"PUT {SERVICE}/scripture/{{detection_id}}/projection": Rule("remote"),
    f"GET {SCREEN}": Rule("remote"),
    f"PATCH {SCREEN}": Rule("remote"),
    f"GET {SCREEN}/images/{{kind}}": Rule("remote", open_here=True),
    f"WS {SCREEN}/live": Rule("remote", open_here=True),
    # A phone that also approves
    f"POST {SERVICE}/scripture": Rule("approver"),
    f"PATCH {SERVICE}/scripture/{{detection_id}}": Rule("approver"),
    f"GET {CHURCH}/search": Rule("approver"),
    "GET /api/bibles": Rule("approver"),
    # An operator
    f"POST {CHURCH}/services": Rule("operator"),
    f"PATCH {SERVICE}": Rule("operator"),
    f"GET {CHURCH}/campuses": Rule("operator"),
    f"PATCH {CHURCH}/bibles": Rule("operator"),
    f"PATCH {SCREEN}/style": Rule("operator"),
    f"PUT {SCREEN}/images/{{kind}}": Rule("operator"),
    f"DELETE {SCREEN}/images/{{kind}}": Rule("operator"),
    "GET /api/speech": Rule("operator"),
    f"GET {SERVICE}/transcript": Rule("operator"),
    f"PATCH {SERVICE}/transcript/{{line_id}}": Rule("operator"),
    f"DELETE {SERVICE}/transcript/{{line_id}}": Rule("operator"),
    f"WS {SERVICE}/listen": Rule("operator", here_only=True),
    f"GET {SERVICE}/results": Rule("operator"),
    f"PUT {SERVICE}/results": Rule("operator"),
    f"GET {CHURCH}/voice-tests": Rule("operator"),
    f"DELETE {CHURCH}/voice-tests/{{test_id}}": Rule("operator"),
    f"WS {CHURCH}/voice-tests/listen": Rule("operator", here_only=True),
    f"GET {SERVICE}/record": Rule("operator"),
    f"PUT {SERVICE}/record": Rule("operator"),
    f"GET {SERVICE}/record/suggestions": Rule("operator"),
    f"GET {SERVICE}/record/file.{{kind}}": Rule("operator"),
    f"GET {CHURCH}/sermons": Rule("operator"),
    f"GET {LESSON}": Rule("operator"),
    f"POST {LESSON}": Rule("operator"),
    f"PATCH {LESSON}": Rule("operator"),
    f"DELETE {LESSON}": Rule("operator"),
    f"PUT {LESSON}/approval": Rule("operator"),
    f"DELETE {LESSON}/approval": Rule("operator"),
    f"PUT {LESSON}/questions": Rule("operator"),
    f"POST {LESSON}/questions": Rule("operator"),
    f"DELETE {LESSON}/questions/{{question_id}}": Rule("operator"),
    f"GET {LESSON}/quiz": Rule("operator"),
    f"PUT {LESSON}/quiz/{{stage}}": Rule("operator"),
    f"GET {LESSON}/learners": Rule("operator"),
    f"DELETE {LESSON}/learners": Rule("operator"),
    f"DELETE {LESSON}/learners/{{learner_id}}": Rule("operator"),
    f"GET {CLOUD}": Rule("operator"),
    "GET /api/network": Rule("operator"),
    f"GET {CHURCH}/phones": Rule("operator"),
    f"PUT {CHURCH}/phones": Rule("operator"),
    f"DELETE {CHURCH}/phones/{{phone_id}}": Rule("operator"),
    # A pastor. Each one finds only their own sermons here, whatever else they may do.
    f"GET {DESK}": Rule("pastor"),
    f"POST {DESK}": Rule("pastor"),
    f"GET {DESK}/{{sermon_id}}": Rule("pastor"),
    f"PATCH {DESK}/{{sermon_id}}": Rule("pastor"),
    f"DELETE {DESK}/{{sermon_id}}": Rule("pastor"),
    f"GET {DESK}/{{sermon_id}}/file.docx": Rule("pastor"),
    f"PUT {DESK}/{{sermon_id}}/sent": Rule("pastor"),
    f"GET {CHURCH}/study": Rule("pastor"),
    # A church administrator
    f"PATCH {CHURCH}": Rule("admin"),
    f"POST {CHURCH}/campuses": Rule("admin"),
    f"PATCH {CHURCH}/campuses/{{campus_id}}": Rule("admin"),
    f"DELETE {CHURCH}/campuses/{{campus_id}}": Rule("admin"),
    f"GET {CHURCH}/people": Rule("admin"),
    f"PUT {CHURCH}/people": Rule("admin"),
    f"PATCH {CHURCH}/people/{{user_id}}": Rule("admin"),
    f"DELETE {CHURCH}/people/{{user_id}}": Rule("admin"),
    f"PUT {CLOUD}/sync": Rule("admin"),
    f"PUT {CLOUD}/questions/{{question_id}}": Rule("admin"),
    # The owner. Whatever touches every church or a secret is done only at this computer.
    "POST /api/churches": Rule("owner"),
    "GET /api/access-events": Rule("owner"),
    "PUT /api/network": Rule("owner", here_only=True),
    f"PUT {CLOUD}/set-up": Rule("owner", here_only=True),
    f"PUT {CLOUD}/code": Rule("owner", here_only=True),
    f"DELETE {CLOUD}": Rule("owner", here_only=True),
    f"DELETE {CLOUD}/online-copy": Rule("owner", here_only=True),
    "PUT /api/cloud/join": Rule("owner", here_only=True),
    "GET /api/backups": Rule("owner", here_only=True),
    "PUT /api/backups": Rule("owner", here_only=True),
    "PUT /api/backups/file": Rule("owner", here_only=True),
    "GET /api/backups/{name}/file": Rule("owner", here_only=True),
    "PUT /api/backups/{name}/restore": Rule("owner", here_only=True),
    "GET /api/models": Rule("owner", here_only=True),
    "DELETE /api/models/old-files": Rule("owner", here_only=True),
    "PUT /api/models/{name}/download": Rule("owner", here_only=True),
    "PUT /api/models/{name}/check": Rule("owner", here_only=True),
    "DELETE /api/models/{name}": Rule("owner", here_only=True),
}


def is_away(connection: HTTPConnection) -> bool:
    return bool(connection.scope.get(AWAY))


def cookie_name(away: bool) -> str:
    # Browsers accept a cookie with "__Host-" only over an encrypted connection.
    return "__Host-sautinexa" if away else "sautinexa"


def look_up(connection: HTTPConnection) -> Visitor:
    away = is_away(connection)
    with Session(connection.app.state.engine) as session:
        return find_visitor(session, connection.cookies.get(cookie_name(away)), away)


def allowed(connection: HTTPConnection, visitor: Visitor) -> tuple[int, str] | None:
    """None when they may, or the reason why not."""
    scope = connection.scope
    method = "WS" if scope["type"] == "websocket" else scope["method"]
    rule = RULES.get(f"{method} {scope['route'].path}")
    if rule is None:
        return 403, "This address has no access rule."
    if visitor.away and rule.here_only:
        return 403, "This can be done only on the church computer."
    if rule.need is None or (rule.open_here and not visitor.away):
        return None
    if not visitor.known:
        return 401, "Sign in first."
    try:
        named = connection.path_params.get("church_id")
        church_id = uuid.UUID(str(named)) if named is not None else None
    except ValueError:
        return 404, "Church not found"
    if visitor.may(rule.need, church_id):
        return None
    if church_id and not visitor.may("remote", church_id):
        return 404, "Church not found"  # not even whether it exists
    return 403, "Your account may not do this. Ask the person who manages SautiNexa."


def guard(connection: HTTPConnection) -> Visitor:
    """Runs before every address."""
    if connection.scope["route"].path == "/api/health":
        return Visitor(away=is_away(connection))  # it must answer when the database cannot
    visitor = look_up(connection)
    refusal = allowed(connection, visitor)
    if refusal and connection.scope["type"] == "websocket":
        raise WebSocketException(1008, refusal[1])
    if refusal:
        raise HTTPException(*refusal)
    return visitor


CurrentVisitor = Annotated[Visitor, Depends(guard)]


def from_our_page(connection: HTTPConnection) -> bool:
    """Browsers let any website open a live connection to SautiNexa, so check who is asking."""
    origin = connection.headers.get("origin")
    if is_away(connection):
        return origin == f"https://{connection.headers.get('host')}"
    return origin in HERE_PAGES
