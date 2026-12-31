from datetime import date

from fastapi import Depends
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import current_user


def get_today() -> date:
    return date.today()


class Ctx:
    """Everything a private endpoint needs. Depending on it enforces authentication."""

    def __init__(self, db: Session = Depends(get_db), user: User = Depends(current_user), today: date = Depends(get_today)):
        self.db, self.user, self.today = db, user, today
        self.lang: str = user.settings.get("language", "en")
