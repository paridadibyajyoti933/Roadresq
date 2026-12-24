from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth.deps import current_user
from app.errors import ApiError
from app.schemas import MatrixIn, RouteIn
from app.services import routing

router = APIRouter(prefix="/api/routes", tags=["routes"], dependencies=[Depends(current_user)])


@router.post("/compute")
def compute(body: RouteIn) -> dict:
    """Fastest route by static road speeds. geometry is [lon, lat] pairs; times_s is the driving time to each of them."""
    r = routing.matrix((body.from_lat, body.from_lon), [(body.to_lat, body.to_lon)], "from_origin", with_path=True)
    leg = r.legs[0]
    if leg is None:
        raise ApiError(404, "no_route", "No road route found between these points")
    return {**r.meta(), "eta_s": round(leg.eta_s, 1), "distance_m": round(leg.distance_m),
            "target_snap_m": round(leg.snap_m, 1), "geometry": [[lon, lat] for lat, lon in leg.path],
            "times_s": [round(t, 2) for t in leg.times]}


@router.post("/matrix")
def matrix(body: MatrixIn) -> dict:
    """ETAs from one origin to many targets with a single search."""
    r = routing.matrix((body.origin.lat, body.origin.lon), [(t.lat, t.lon) for t in body.targets], "from_origin")
    return {**r.meta(), "results": [
        None if leg is None else {"eta_s": round(leg.eta_s, 1), "distance_m": round(leg.distance_m),
                                  "snap_m": round(leg.snap_m, 1)} for leg in r.legs]}
