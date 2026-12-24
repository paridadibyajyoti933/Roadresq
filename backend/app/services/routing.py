"""Routing providers. Static road speeds only: no live traffic, and every result says so."""
from __future__ import annotations

import gzip
import json
import logging
import math
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal, Protocol

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from app.config import policy, settings
from app.services import metrics
from app.services.clock import clock, iso
from app.services.geo import haversine_m

log = logging.getLogger("roadresq.routing")
LatLon = tuple[float, float]
Direction = Literal["to_origin", "from_origin"]
TRAFFIC_NOTE = "static road speeds, no live traffic"


@dataclass
class Leg:
    eta_s: float
    distance_m: float
    snap_m: float  # target point to the nearest road node; not included in the ETA
    path: list[LatLon] = field(default_factory=list)  # in travel direction
    times: list[float] = field(default_factory=list)  # seconds from the start of the path, one per point


@dataclass
class RouteResult:
    provider: str
    computed_at: datetime
    search_ms: float
    origin_snap_m: float
    legs: list[Leg | None]  # same order as targets; None = no road route

    def meta(self) -> dict:
        return {"provider": self.provider, "computed_at": iso(self.computed_at), "traffic_note": TRAFFIC_NOTE,
                "search_ms": round(self.search_ms, 2), "origin_snap_m": round(self.origin_snap_m, 1)}


class Provider(Protocol):
    name: str

    def matrix(self, origin: LatLon, targets: list[LatLon], direction: Direction,
               with_path: bool = False) -> RouteResult: ...


class HaversineFallbackProvider:
    name = "Straight-line fallback (rough estimate)"

    def matrix(self, origin: LatLon, targets: list[LatLon], direction: Direction,
               with_path: bool = False) -> RouteResult:
        t0, p = time.perf_counter(), policy("speeds")
        legs: list[Leg | None] = []
        for t in targets:
            d = haversine_m(*origin, *t) * p["road_factor_haversine"]
            ends = [t, origin] if direction == "to_origin" else [origin, t]
            eta = d / (p["haversine_kmh"] / 3.6)
            legs.append(Leg(eta, d, 0.0, ends, [0.0, eta]) if with_path else Leg(eta, d, 0.0))
        return RouteResult(self.name, clock.now(), (time.perf_counter() - t0) * 1000, 0.0, legs)


class OsmGraphProvider:
    """One single-source Dijkstra (SciPy sparse graph) from the origin answers every target at once.
    Snapping uses a KD-tree over the strongly connected part of the graph."""

    name = "OSM road graph"
    CACHE_TTL_S = 60
    CACHE_MAX = 32

    def __init__(self, path: Path) -> None:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            g = json.load(f)
        self.pos: list[LatLon] = [(lat, lon) for _, lat, lon in g["nodes"]]
        index = {n[0]: i for i, n in enumerate(g["nodes"])}
        # Fastest of any parallel edges: (u, v) -> (seconds, metres, bend points [lat, lon, ...]).
        self.edge: dict[tuple[int, int], tuple[float, float, list[float]]] = {}
        for e in g["edges"]:
            k = (index[e[0]], index[e[1]])
            if k not in self.edge or e[3] < self.edge[k][0]:
                self.edge[k] = (e[3], e[2], e[4] if len(e) > 4 else [])
        n = len(self.pos)
        uv = np.array(list(self.edge), dtype=np.int32).reshape(-1, 2)
        secs = np.array([max(v[0], 1e-3) for v in self.edge.values()])  # a stored 0 would mean "no edge"
        self.fwd = csr_matrix((secs, (uv[:, 0], uv[:, 1])), shape=(n, n))
        self.rev = self.fwd.T.tocsr()
        # Strongly connected part only, so snapping never lands on a one-way stub at the map edge.
        _, labels = connected_components(self.fwd, directed=True, connection="strong")
        self._snappable: list[int] = np.flatnonzero(labels == np.bincount(labels).argmax()).tolist()
        lat = np.array([self.pos[i][0] for i in self._snappable])
        lon = np.array([self.pos[i][1] for i in self._snappable])
        self._kx = math.cos(math.radians(float(lat.mean())))  # equirectangular: fine at city scale
        self._kd = cKDTree(np.column_stack([lat, lon * self._kx]))
        self._cache: dict[tuple[int, Direction], tuple[float, tuple[np.ndarray, np.ndarray]]] = {}
        self._lock = threading.Lock()

    def snap(self, p: LatLon) -> tuple[int, float]:
        """Nearest node and its distance in metres."""
        _, i = self._kd.query([p[0], p[1] * self._kx])
        node = self._snappable[int(i)]
        return node, haversine_m(*p, *self.pos[node])

    def _tree(self, src: int, direction: Direction) -> tuple[np.ndarray, np.ndarray]:
        key, now = (src, direction), time.monotonic()
        with self._lock:
            hit = self._cache.get(key)
        if hit and now - hit[0] < self.CACHE_TTL_S:
            return hit[1]
        tree = dijkstra(self.rev if direction == "to_origin" else self.fwd, indices=src, return_predecessors=True)
        with self._lock:
            self._cache.pop(key, None)
            while len(self._cache) >= self.CACHE_MAX:
                self._cache.pop(next(iter(self._cache)))  # oldest first
            self._cache[key] = (now, tree)
        return tree

    def _walk(self, node: int, pred: np.ndarray, direction: Direction, with_path: bool) -> tuple[float, list[LatLon], list[float]]:
        """Length and shape from the target back to the origin along the search tree."""
        length, path, times, at, n = 0.0, [], [], 0.0, node
        while n >= 0:
            if with_path:
                path.append(self.pos[n])
                times.append(at)
            p = int(pred[n])
            if p < 0:
                break
            u, v = (n, p) if direction == "to_origin" else (p, n)  # the real road direction
            secs, metres, shape = self.edge[(u, v)]
            length += metres
            if with_path:
                pts = [(shape[i], shape[i + 1]) for i in range(0, len(shape), 2)]
                pts = pts if direction == "to_origin" else pts[::-1]
                bends = [self.pos[n], *pts, self.pos[p]]
                part = [math.dist(a, b) for a, b in zip(bends, bends[1:])]  # constant speed within one road segment
                done = 0.0
                for q, d in zip(pts, part):
                    done += d
                    path.append(q)
                    times.append(at + secs * done / (sum(part) or 1))
                at += secs
            n = p
        if direction == "from_origin":
            path.reverse()
            times = [at - t for t in reversed(times)]
        return length, path, times

    @lru_cache(maxsize=64)  # noqa: B019: one provider for the process lifetime
    def reach(self, src: int, seconds: float) -> list[list[float]]:
        """Road segments fully reachable within `seconds` from node src: one bounded search, cached per node."""
        dist = dijkstra(self.fwd, indices=src, limit=seconds)
        uv = np.array(list(self.edge), dtype=np.int32)
        ok = np.isfinite(dist[uv[:, 0]]) & np.isfinite(dist[uv[:, 1]])
        pos = np.array(self.pos)
        segs = np.hstack([pos[uv[ok, 0]], pos[uv[ok, 1]]]).round(5)
        return segs.tolist()

    def matrix(self, origin: LatLon, targets: list[LatLon], direction: Direction,
               with_path: bool = False) -> RouteResult:
        t0, max_snap = time.perf_counter(), policy("speeds")["max_snap_m"]
        src, origin_snap = self.snap(origin)
        if origin_snap > max_snap:  # outside the mapped area: a graph ETA would be wrong
            return HaversineFallbackProvider().matrix(origin, targets, direction, with_path)
        dist, pred = self._tree(src, direction)
        legs: list[Leg | None] = []
        for t in targets:
            node, snap_m = self.snap(t)
            if snap_m > max_snap or math.isinf(dist[node]):
                legs.append(None)
                continue
            length, path, times = self._walk(node, pred, direction, with_path)
            legs.append(Leg(float(dist[node]), length, snap_m, path, times))
        return RouteResult(self.name, clock.now(), (time.perf_counter() - t0) * 1000, origin_snap, legs)


@lru_cache
def get_provider() -> Provider:
    """ROUTING_PROVIDER: auto (graph, else fallback) | osm (graph required) | haversine."""
    mode = settings.routing_provider
    if mode == "haversine":
        return HaversineFallbackProvider()
    try:
        return OsmGraphProvider(settings.graph_path)
    except (OSError, EOFError, ValueError, KeyError) as e:
        if mode == "osm":
            raise
        log.warning("road graph unavailable (%s); using straight-line fallback", e)
        return HaversineFallbackProvider()


def matrix(origin: LatLon, targets: list[LatLon], direction: Direction, with_path: bool = False) -> RouteResult:
    r = get_provider().matrix(origin, targets, direction, with_path)
    metrics.observe("route_search", r.search_ms, {"provider": r.provider, "targets": len(targets)})
    log.info("route search provider=%s targets=%d ms=%.1f", r.provider, len(targets), r.search_ms)
    return r
