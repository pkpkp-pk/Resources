from fastapi import APIRouter, Query

from ..errors import api_error
from ..geocode import GeocodeError, resolve_area

router = APIRouter(prefix="/v1/geo", tags=["geo"])


@router.get("/resolve")
def resolve(q: str = Query(..., min_length=1, max_length=160)):
    try:
        result = resolve_area(q)
    except GeocodeError:
        raise api_error(503, "geocode_unavailable",
                        "Area lookup service is unavailable.", "Retry in a minute.")
    if not result:
        raise api_error(404, "area_not_found",
                        "No matching area found. Try a city name or a 6-digit PIN code.")
    return result
