"""Health check: is the backend running, and is its database usable?"""

import logging

from fastapi import APIRouter, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from app.config import APP_VERSION
from app.database import applied_revision, latest_revision
from app.schemas import DatabaseHealth, Health

router = APIRouter(prefix="/api/health", tags=["health"])
logger = logging.getLogger(__name__)


@router.get("", responses={503: {"model": Health}})
def read_health(request: Request, response: Response) -> Health:
    try:
        revision = applied_revision(request.app.state.engine)
        database = DatabaseHealth(
            connected=True, up_to_date=revision == latest_revision(), revision=revision
        )
    except SQLAlchemyError:
        logger.exception("Health check could not read the database")
        database = DatabaseHealth(connected=False, up_to_date=False, revision=None)

    healthy = database.connected and database.up_to_date
    if not healthy:
        response.status_code = 503
    return Health(status="ok" if healthy else "error", version=APP_VERSION, database=database)
