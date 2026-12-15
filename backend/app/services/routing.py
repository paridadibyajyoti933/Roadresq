"""Routing providers. Static road speeds only: no live traffic, and every result says so."""
from __future__ import annotations

import gzip
import heapq
import json
import logging
import math
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal, Protocol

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
            legs.append(Leg(d / (p["haversine_kmh"] / 3.6), d, 0.0, ends if with_path else []))
        return RouteResult(self.name, clock.now(), (time.perf_counter() - t0) * 1000, 0.0, legs)


@dataclass
class _Tree:
    time_s: list[float]
    length_m: list[float]
    prev: list[int]


class OsmGraphProvider:
    """One single-source Dijkstra from the origin answers every target at once (matrix equivalent)."""

    name = "OSM road graph"
    CELL = 0.005  # degrees; snap grid
    CACHE_TTL_S = 60
    CACHE_MAX = 32

    def __init__(self, path: Path) -> None:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            g = json.load(f)
        self.pos: list[LatLon] = [(lat, lon) for _, lat, lon in g["nodes"]]
        index = {n[0]: i for i, n in enumerate(g["nodes"])}
        self.fwd: list[list[tuple[int, float, float]]] = [[] for _ in self.pos]
        self.rev: list[list[tuple[int, float, float]]] = [[] for _ in self.pos]
        for u, v, length, secs in g["edges"]:
            self.fwd[index[u]].append((index[v], secs, length))
            self.rev[index[v]].append((index[u], secs, length))
        self._cache: dict[tuple[int, Direction], tuple[float, _Tree]] = {}
        self._lock = threading.Lock()
        self._snappable = self._strong_component()
        self._grid: dict[tuple[int, int], list[int]] = defaultdict(list)
        for i in self._snappable:
            self._grid[self._cell(*self.pos[i])].append(i)

    def _strong_component(self) -> list[int]:
        """Nodes reachable both ways, so snapping never lands on a one-way stub at the map edge."""
        best: list[int] = []
        for hub in range(min(20, len(self.pos))):
            a, b = self._search(hub, self.fwd).time_s, self._search(hub, self.rev).time_s
            both = [i for i in range(len(self.pos)) if a[i] < math.inf and b[i] < math.inf]
            best = max(best, both, key=len)
            if len(best) * 2 > len(self.pos):
                break
        return best

    def _cell(self, lat: float, lon: float) -> tuple[int, int]:
        return math.floor(lat / self.CELL), math.floor(lon / self.CELL)

    def snap(self, p: LatLon) -> tuple[int, float]:
        """Nearest node and its distance in metres."""
        ci, cj = self._cell(*p)
        # Shorter side of a cell near p (longitude side; 0.99 covers the change over the searched rings).
        cell_m = 0.99 * haversine_m(p[0], 0, p[0], self.CELL)
        best, best_d = -1, math.inf
        for k in range(20):
            for i in range(ci - k, ci + k + 1):
                step = 1 if k == 0 or abs(i - ci) == k else 2 * k  # only the ring, not its inside
                for j in range(cj - k, cj + k + 1, step):
                    for n in self._grid.get((i, j), ()):
                        d = haversine_m(*p, *self.pos[n])
                        if d < best_d:
                            best, best_d = n, d
            if best_d <= k * cell_m:
                return best, best_d
        n = min(self._snappable, key=lambda m: haversine_m(*p, *self.pos[m]))
        return n, haversine_m(*p, *self.pos[n])

    @staticmethod
    def _search(src: int, adj: list[list[tuple[int, float, float]]]) -> _Tree:
        n = len(adj)
        t = _Tree([math.inf] * n, [0.0] * n, [-1] * n)
        t.time_s[src] = 0.0
        heap = [(0.0, src)]
        while heap:
            d, u = heapq.heappop(heap)
            if d > t.time_s[u]:
                continue
            for v, secs, length in adj[u]:
                nd = d + secs
                if nd < t.time_s[v]:
                    t.time_s[v], t.length_m[v], t.prev[v] = nd, t.length_m[u] + length, u
                    heapq.heappush(heap, (nd, v))
        return t

    def _tree(self, src: int, direction: Direction) -> _Tree:
        key, now = (src, direction), time.monotonic()
        with self._lock:
            hit = self._cache.get(key)
        if hit and now - hit[0] < self.CACHE_TTL_S:
            return hit[1]
        tree = self._search(src, self.rev if direction == "to_origin" else self.fwd)
        with self._lock:
            self._cache.pop(key, None)
            while len(self._cache) >= self.CACHE_MAX:
                self._cache.pop(next(iter(self._cache)))  # oldest first
            self._cache[key] = (now, tree)
        return tree

    def matrix(self, origin: LatLon, targets: list[LatLon], direction: Direction,
               with_path: bool = False) -> RouteResult:
        t0, max_snap = time.perf_counter(), policy("speeds")["max_snap_m"]
        src, origin_snap = self.snap(origin)
        if origin_snap > max_snap:  # outside the mapped area: a graph ETA would be wrong
            return HaversineFallbackProvider().matrix(origin, targets, direction, with_path)
        tree = self._tree(src, direction)
        legs: list[Leg | None] = []
        for t in targets:
            node, snap_m = self.snap(t)
            if snap_m > max_snap or tree.time_s[node] == math.inf:
                legs.append(None)
                continue
            path: list[LatLon] = []
            if with_path:
                n = node
                while n != -1:
                    path.append(self.pos[n])
                    n = tree.prev[n]
                if direction == "from_origin":
                    path.reverse()
            legs.append(Leg(tree.time_s[node], tree.length_m[node], snap_m, path))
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
