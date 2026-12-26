"""The online copy: a PostgreSQL database, such as the free one from Neon.

The owner's address is used once, to prepare the database. It is never saved. After that, each
church has its own database user, and PostgreSQL itself refuses to show it another church's rows.
The connection code holds that user's password, so it is a secret.
"""

import base64
import json
import re
import secrets
import ssl
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import unquote, urlsplit

from pg8000.exceptions import DatabaseError, InterfaceError
from pg8000.native import Connection

FORMAT = 4  # goes up when an older SautiNexa could no longer read the online copy
PREFIX = "SAUTINEXA1-"
BATCH_BYTES = 1_500_000
TIMEOUT_SECONDS = 30

PREPARE = """
CREATE SCHEMA IF NOT EXISTS sautinexa;
CREATE TABLE IF NOT EXISTS sautinexa.churches (
    church_id uuid PRIMARY KEY,
    format integer NOT NULL,
    last_seq bigint NOT NULL DEFAULT 0,
    deleted boolean NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS sautinexa.records (
    church_id uuid NOT NULL REFERENCES sautinexa.churches,
    kind text NOT NULL,
    id text NOT NULL,
    seq bigint NOT NULL,
    data jsonb,
    device text NOT NULL,
    PRIMARY KEY (church_id, kind, id)
);
CREATE INDEX IF NOT EXISTS records_by_seq ON sautinexa.records (church_id, seq);
ALTER TABLE sautinexa.churches ENABLE ROW LEVEL SECURITY;
ALTER TABLE sautinexa.records ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS own_church ON sautinexa.churches;
DROP POLICY IF EXISTS own_church ON sautinexa.records;
CREATE POLICY own_church ON sautinexa.churches
    USING (current_user = 'sautinexa_' || replace(church_id::text, '-', ''));
CREATE POLICY own_church ON sautinexa.records
    USING (current_user = 'sautinexa_' || replace(church_id::text, '-', ''))
"""


class CloudError(Exception):
    """A problem, explained for the operator."""


class Offline(CloudError):
    """The online copy cannot be reached now. Trying again later can work."""


class AlreadyOnline(CloudError):
    """This church has an online copy already."""


@dataclass(frozen=True)
class Address:
    host: str
    port: int
    database: str
    user: str
    password: str


@dataclass(frozen=True)
class Change:
    """One record in the online copy. No data means that it was deleted."""

    kind: str
    id: str
    data: dict[str, Any] | None
    device: str


def read_owner_address(typed: str) -> Address:
    """Finds the address in what the person pasted, such as a whole psql command."""
    found = re.search(r"postgres(?:ql)?://[^\s'\"]+", typed)
    try:
        parts = urlsplit(found[0]) if found else None
        if not parts or not (parts.hostname and parts.username and parts.password):
            raise ValueError
        # SautiNexa needs its own connection, and Neon's shared one has "-pooler" in its name.
        host = re.sub(r"^([^.]+)-pooler\.", r"\1.", parts.hostname)
        return Address(
            host,
            parts.port or 5432,
            unquote(parts.path.lstrip("/")) or "postgres",
            unquote(parts.username),
            unquote(parts.password),
        )
    except ValueError as error:
        raise CloudError(
            "This is not a connection string. In Neon, press Connect, show the password, and copy "
            "the whole line that starts with postgresql://"
        ) from error


def user_of(church_id: uuid.UUID) -> str:
    return f"sautinexa_{church_id.hex}"


def write_code(church_id: uuid.UUID, address: Address) -> str:
    text = json.dumps({"church": str(church_id), **asdict(address)})
    return PREFIX + base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def read_code(code: str) -> tuple[uuid.UUID, Address]:
    code = "".join(code.split())
    try:
        if not code.startswith(PREFIX):
            raise ValueError
        packed = code.removeprefix(PREFIX)
        parts = json.loads(base64.urlsafe_b64decode(packed + "=" * (-len(packed) % 4)))
        church_id = uuid.UUID(parts.pop("church"))
        return church_id, Address(**parts)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise CloudError("This is not a whole connection code. Copy all of it again.") from error


@contextmanager
def connect(address: Address) -> Iterator[Connection]:
    """One transaction. It is undone if anything goes wrong."""
    # Only a database on this same computer, as in our tests, may be used without encryption.
    local = address.host in ("127.0.0.1", "localhost")
    connection = None
    try:
        connection = Connection(
            address.user,
            host=address.host,
            port=address.port,
            database=address.database,
            password=address.password,
            timeout=TIMEOUT_SECONDS,
            ssl_context=False if local else ssl.create_default_context(),
            application_name="SautiNexa",
        )
        connection.run("BEGIN")
        connection.run("SET LOCAL idle_in_transaction_session_timeout = '60s'")
        connection.run("SET LOCAL lock_timeout = '20s'")
        yield connection
        connection.run("COMMIT")
    except ssl.SSLCertVerificationError as error:
        raise CloudError(
            "The online database could not prove who it is, so nothing was sent. Check that the "
            "date and time of this computer are right."
        ) from error
    except (InterfaceError, OSError) as error:
        raise Offline("The online copy cannot be reached. Check your internet.") from error
    except DatabaseError as error:
        raise explain(error) from error
    finally:
        if connection is not None:
            try:
                connection.close()
            except (InterfaceError, OSError):
                pass  # the internet dropped, and the database ends the connection by itself


def explain(error: DatabaseError) -> CloudError:
    details = error.args[0] if error.args and isinstance(error.args[0], dict) else {}
    kind, words = details.get("C", ""), details.get("M", str(error))
    if kind in ("28P01", "28000") or "password authentication" in words:
        return CloudError(
            "The online database did not accept the password. The code may have been replaced by a "
            "new one."
        )
    if kind in ("55P03", "25P03") or kind.startswith(("57", "08", "53")):
        return Offline(f"The online database is busy or stopped: {words}")
    return CloudError(f"The online database answered: {words}")


def prepare(owner: Address, church_id: uuid.UUID, replace: bool) -> str:
    """Creates the tables, and a user that sees only this church. Returns the connection code.

    With replace, a church that is already online gets a new password, and older codes stop working.
    """
    user, password = user_of(church_id), secrets.token_urlsafe(32)
    with connect(owner) as database:
        # Two people preparing at the same time wait for each other.
        database.run("SELECT pg_advisory_xact_lock(7288466)")
        exists = database.run("SELECT 1 FROM pg_roles WHERE rolname = :user", user=user)
        if exists and not replace:
            raise AlreadyOnline(
                "This church is already online. Use the connection code from the other computer, "
                "or make a new code. A new code stops the old one on every computer."
            )
        for statement in PREPARE.split(";"):
            database.run(statement)
        # These cannot be sent as values. Both hold only letters, digits, "-" and "_".
        action = "ALTER" if exists else "CREATE"
        database.run(f"{action} ROLE {user} LOGIN PASSWORD '{password}'")
        database.run(f"GRANT USAGE ON SCHEMA sautinexa TO {user}")
        database.run(f"GRANT SELECT, UPDATE ON sautinexa.churches TO {user}")
        database.run(f"GRANT SELECT, INSERT, UPDATE, DELETE ON sautinexa.records TO {user}")
        database.run(
            "INSERT INTO sautinexa.churches (church_id, format) VALUES (:id, :format) "
            "ON CONFLICT (church_id) DO UPDATE SET deleted = false",
            id=church_id,
            format=FORMAT,
        )
    return write_code(church_id, Address(owner.host, owner.port, owner.database, user, password))


class OnlineCopy:
    """One church's rows, inside one transaction."""

    def __init__(self, database: Connection, church_id: uuid.UUID) -> None:
        self._database = database
        self._church_id = church_id
        # Other computers of this church wait here until we have finished, so nobody's changes
        # can slip in between reading and writing.
        found = database.run(
            "SELECT format, last_seq, deleted FROM sautinexa.churches "
            "WHERE church_id = :church FOR UPDATE",
            church=church_id,
        )
        if not found or found[0][2]:
            raise CloudError(
                "The online copy of this church was deleted. The records on this computer are safe."
            )
        if found[0][0] > FORMAT:
            raise CloudError("Another computer has a newer SautiNexa. Update this one first.")
        if found[0][0] < FORMAT:
            # An older SautiNexa would lose what this one adds, such as the two-language screen.
            database.run(
                "UPDATE sautinexa.churches SET format = :format WHERE church_id = :church",
                format=FORMAT,
                church=church_id,
            )
        self.last_seq: int = found[0][1]

    def changes(self, after: int) -> list[Change]:
        rows = self._database.run(
            "SELECT kind, id, data, device FROM sautinexa.records "
            "WHERE church_id = :church AND seq > :after",
            church=self._church_id,
            after=after,
        )
        return [Change(*row) for row in rows]

    def save(self, changes: list[Change]) -> None:
        if not changes:
            return
        self.last_seq += 1
        batch, size = [], 0
        for change in changes:
            text = json.dumps({"kind": change.kind, "id": change.id, "data": change.data})
            if batch and size + len(text) > BATCH_BYTES:
                self._send(batch, change.device)
                batch, size = [], 0
            batch.append(text)
            size += len(text)
        self._send(batch, changes[0].device)
        self._database.run(
            "UPDATE sautinexa.churches SET last_seq = :seq WHERE church_id = :church",
            seq=self.last_seq,
            church=self._church_id,
        )

    def _send(self, batch: list[str], device: str) -> None:
        # Many records in one message, because each message takes a while to reach Europe and back.
        self._database.run(
            "INSERT INTO sautinexa.records (church_id, kind, id, seq, data, device) "
            "SELECT :church, kind, id, :seq, nullif(data, 'null'), :device "
            "FROM jsonb_to_recordset(CAST(:batch AS jsonb)) "
            "AS sent(kind text, id text, data jsonb) "
            "ON CONFLICT (church_id, kind, id) DO UPDATE "
            "SET seq = excluded.seq, data = excluded.data, device = excluded.device",
            church=self._church_id,
            seq=self.last_seq,
            device=device,
            batch=f"[{','.join(batch)}]",
        )

    def delete(self) -> None:
        self._database.run(
            "DELETE FROM sautinexa.records WHERE church_id = :church", church=self._church_id
        )
        self._database.run(
            "UPDATE sautinexa.churches SET deleted = true WHERE church_id = :church",
            church=self._church_id,
        )


@contextmanager
def open_copy(code: str) -> Iterator[OnlineCopy]:
    church_id, address = read_code(code)
    with connect(address) as database:
        yield OnlineCopy(database, church_id)
