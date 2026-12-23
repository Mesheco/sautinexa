"""An online copy in memory, for computers without PostgreSQL. It follows the same rules."""

import json
import uuid
from contextlib import contextmanager

from app.cloud import store, sync
from app.cloud.store import AlreadyOnline, Change, CloudError, Offline


class FakeCloud:
    def __init__(self, monkeypatch):
        self.churches = {}
        self.internet = True
        self.visits = 0
        self.visiting = lambda: None  # something that happens elsewhere during a visit
        for name in ("open_copy", "connect", "prepare", "OnlineCopy"):
            monkeypatch.setattr(sync, name, getattr(self, name))

    def prepare(self, owner, church_id, replace):
        self.check_internet()
        if church_id in self.churches and not replace:
            raise AlreadyOnline("This church is already online.")
        known = self.churches.setdefault(church_id, {"seq": 0, "rows": {}, "deleted": False})
        known["deleted"] = False
        known["password"] = uuid.uuid4().hex
        address = store.Address("fake", 1, "db", "user", known["password"])
        return store.write_code(church_id, address)

    def check_internet(self):
        if not self.internet:
            raise Offline("The online copy cannot be reached. Check your internet.")

    @contextmanager
    def connect(self, address):
        self.check_internet()
        yield address

    def OnlineCopy(self, _address, church_id):  # noqa: N802
        return FakeCopy(self.churches[church_id])

    @contextmanager
    def open_copy(self, code):
        self.check_internet()
        self.visits += 1
        church_id, address = store.read_code(code)
        church = self.churches[church_id]
        if address.password != church["password"]:
            raise CloudError("The online database did not accept the password.")
        copy = FakeCopy(church)
        yield copy
        self.visiting()
        self.check_internet()  # it can drop before the end, and then nothing is saved
        church.update(seq=copy.last_seq, rows=copy.rows, deleted=copy.deleted)


class FakeCopy:
    def __init__(self, church):
        if church["deleted"]:
            raise CloudError("The online copy of this church was deleted.")
        self.last_seq, self.rows, self.deleted = church["seq"], dict(church["rows"]), False

    def changes(self, after):
        return [
            Change(kind, key, json.loads(data), device)
            for (kind, key), (seq, data, device) in self.rows.items()
            if seq > after
        ]

    def save(self, changes):
        if changes:
            self.last_seq += 1
        for one in changes:
            self.rows[one.kind, one.id] = (self.last_seq, json.dumps(one.data), one.device)

    def delete(self):
        self.rows, self.deleted = {}, True
