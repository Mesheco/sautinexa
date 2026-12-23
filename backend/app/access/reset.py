"""Gives the owner a new password. Only somebody who can use this computer can run it.

From the backend folder: python -m app.access.reset
"""

import getpass
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access.accounts import end_sign_ins, note
from app.access.passwords import scramble
from app.config import Settings
from app.database import build_engine
from app.models import User


def main() -> int:
    with Session(build_engine(Settings().database_url)) as session:
        owner = session.scalar(select(User).where(User.owner))
        if owner is None:
            print("Sign-in is not turned on, so there is no password. Just start SautiNexa.")
            return 0
        print(f"The owner is {owner.name}. The user name is: {owner.username}")
        print("Type a new password of at least 10 letters or numbers. It stays invisible.")
        first = getpass.getpass("New password: ")
        if not 10 <= len(first) <= 200 or owner.username in first.lower() or len(set(first)) < 5:
            print("This password is too easy to guess. Nothing was changed.")
            return 1
        if first != getpass.getpass("The same password again: "):
            print("The two were different. Nothing was changed.")
            return 1
        owner.password = scramble(first)
        end_sign_ins(session, owner.id)
        note(session, "Somebody at this computer", f"Reset the password of {owner.name}")
        session.commit()
        print("The password was changed. Sign in with it in SautiNexa.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
