import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, MapLayerMouseEvent } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";

export interface MapPoint {
  id: number;
  lat: number;
  lon: number;
  color: string;
  label: string;
  stale?: string; // units only: age text when the position is old; drawn as a ring with the age
  tag?: "designated" | "limited" | "unknown"; // hospitals only
  heading?: number; // cameras only: view direction, degrees from north
}

const STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      maxzoom: 19,
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    },
  },
  // Muted base so the route and markers stand out.
  layers: [{ id: "osm", type: "raster", source: "osm", paint: { "raster-saturation": -0.85, "raster-contrast": -0.15, "raster-opacity": 0.85 } }],
};
const NONE: MapPoint[] = [];
const CENTER: [number, number] = [85.84, 20.36]; // between Bhubaneswar and Cuttack
const ROUTE = "#c2185b";
export const TAG_COLOR = { designated: "#00704a", limited: "#b35900", unknown: "#6b7280" } as const;
const CLUSTER_ABOVE = 5;
// 3D buildings: OpenFreeMap vector tiles (OpenStreetMap data, no key). Requested only while 3D is on.
const BUILDINGS = "https://tiles.openfreemap.org/planet";

const toGeo = (pts: MapPoint[], extra: (p: MapPoint) => object = () => ({})) => ({
  type: "FeatureCollection" as const,
  features: pts.map((p) => ({
    type: "Feature" as const,
    id: p.id,
    geometry: { type: "Point" as const, coordinates: [p.lon, p.lat] },
    properties: { id: p.id, color: p.color, label: p.label, ...extra(p) },
  })),
});
const toLine = (route: [number, number][] | null) => ({
  type: "FeatureCollection" as const,
  features: route ? [{ type: "Feature" as const, properties: {}, geometry: { type: "LineString" as const, coordinates: route } }] : [],
});
const toSegs = (s: number[][] | null) => ({
  type: "FeatureCollection" as const,
  features: s?.length ? [{ type: "Feature" as const, properties: {}, geometry: { type: "MultiLineString" as const, coordinates: s.map(([a, b, c, d]) => [[b, a], [d, c]]) } }] : [],
});
const bearing = (a: MapPoint, b: MapPoint) => {
  const r = Math.PI / 180, y = Math.sin((b.lon - a.lon) * r) * Math.cos(b.lat * r);
  const x = Math.cos(a.lat * r) * Math.sin(b.lat * r) - Math.sin(a.lat * r) * Math.cos(b.lat * r) * Math.cos((b.lon - a.lon) * r);
  return (Math.atan2(y, x) / r + 360) % 360;
};

function icon(draw: (c: CanvasRenderingContext2D) => void, size = 24) {
  const cv = document.createElement("canvas");
  cv.width = cv.height = size;
  const c = cv.getContext("2d")!;
  draw(c);
  return c.getImageData(0, 0, size, size);
}
const arrow = icon((c) => { c.fillStyle = "#111"; c.beginPath(); c.moveTo(12, 0); c.lineTo(19, 13); c.lineTo(5, 13); c.closePath(); c.fill(); });
const cross = (color: string) => icon((c) => {
  c.fillStyle = "#fff"; c.fillRect(1, 1, 22, 22); c.strokeStyle = color; c.lineWidth = 2; c.strokeRect(1, 1, 22, 22);
  c.fillStyle = color; c.fillRect(9, 4, 6, 16); c.fillRect(4, 9, 16, 6);
});

type Layers = { units: boolean; hospitals: boolean; routes: boolean; cameras: boolean };

/** OSM raster map: incidents (clustered above 5), units with heading arrows and stale rings, hospitals with
 * capability tags, one route line. Tiles need internet; the rest of the app does not. */
export function MapView({ points, resources = NONE, hospitals = NONE, route = null, reach = null, cameras = NONE, selected, onPick, small, zoom = 10.5, follow, etaChip }: {
  reach?: number[][] | null; // [lat1, lon1, lat2, lon2] road segments: the reach area
  cameras?: MapPoint[]; // SIMULATED demo cameras, with view direction
  points: MapPoint[];
  resources?: MapPoint[];
  hospitals?: MapPoint[];
  route?: [number, number][] | null; // [lon, lat], drawn under the markers
  selected?: number | null;
  onPick?: (id: number) => void;
  small?: boolean;
  zoom?: number;
  follow?: { lat: number; lon: number; label: string } | null; // unit the follow button tracks
  etaChip?: string | null;
}) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const ready = useRef(false);
  const clustered = useRef<boolean | null>(null);
  const last = useRef(new Map<number, { p: MapPoint; heading?: number }>());
  const staleMarkers = useRef<maplibregl.Marker[]>([]);
  const [layers, setLayers] = useState<Layers>({ units: true, hospitals: true, routes: true, cameras: true });
  const [following, setFollowing] = useState(false);
  const [three, setThree] = useState(false);
  const latest = useRef({ points, resources, hospitals, route, reach, cameras, selected, onPick, layers });
  latest.current = { points, resources, hospitals, route, reach, cameras, selected, onPick, layers };

  function addIncidents(m: maplibregl.Map, cluster: boolean) {
    ["pts", "pts-cluster"].forEach((l) => m.getLayer(l) && m.removeLayer(l));
    if (m.getSource("pts")) m.removeSource("pts");
    m.addSource("pts", { type: "geojson", data: toGeo(latest.current.points), cluster, clusterRadius: 40, clusterMaxZoom: 13 });
    m.addLayer({ id: "pts-cluster", type: "circle", source: "pts", filter: ["has", "point_count"],
      paint: { "circle-radius": ["step", ["get", "point_count"], 14, 10, 18, 25, 24], "circle-color": "#333", "circle-opacity": 0.75, "circle-stroke-color": "#fff", "circle-stroke-width": 2 } });
    m.addLayer({ id: "pts", type: "circle", source: "pts", filter: ["!", ["has", "point_count"]],
      paint: { "circle-radius": ["case", ["==", ["get", "id"], latest.current.selected ?? -1], 11, 8],
        "circle-color": ["get", "color"], "circle-stroke-color": "#111", "circle-stroke-width": 2 } });
    clustered.current = cluster;
  }

  useEffect(() => {
    const center: [number, number] = points.length === 1 ? [points[0].lon, points[0].lat] : CENTER;
    const m = new maplibregl.Map({ container: el.current!, style: STYLE, center, zoom });
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    m.on("load", () => {
      m.addImage("arrow", arrow);
      (Object.keys(TAG_COLOR) as (keyof typeof TAG_COLOR)[]).forEach((k) => m.addImage(`h-${k}`, cross(TAG_COLOR[k])));
      m.addSource("reach", { type: "geojson", data: toSegs(null) });
      m.addLayer({ id: "reach", type: "line", source: "reach", paint: { "line-color": "#009e73", "line-width": 3, "line-opacity": 0.45 } });
      m.addSource("route", { type: "geojson", data: toLine(null) });
      m.addLayer({ id: "route", type: "line", source: "route", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": ROUTE, "line-width": 6, "line-opacity": 0.9 } });
      m.addSource("cam", { type: "geojson", data: toGeo([]) });
      m.addLayer({ id: "cam-view", type: "symbol", source: "cam", layout: { "icon-image": "arrow", "icon-size": 0.7, "icon-rotate": ["get", "heading"], "icon-rotation-alignment": "map", "icon-offset": [0, -16], "icon-allow-overlap": true } });
      m.addLayer({ id: "cam", type: "circle", source: "cam", paint: { "circle-radius": 5, "circle-color": ["get", "color"], "circle-stroke-color": "#111", "circle-stroke-width": 1.5 } });
      m.addSource("hosp", { type: "geojson", data: toGeo([]) });
      m.addLayer({ id: "hosp", type: "symbol", source: "hosp", layout: { "icon-image": ["concat", "h-", ["get", "tag"]], "icon-size": 0.8, "icon-allow-overlap": true } });
      m.addSource("res", { type: "geojson", data: toGeo([]) });
      m.addLayer({ id: "res-ring", type: "circle", source: "res", filter: ["get", "stale"], paint: { "circle-radius": 14, "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#cc79a7", "circle-stroke-width": 3 } });
      m.addLayer({ id: "res", type: "circle", source: "res", paint: { "circle-radius": 6, "circle-color": ["get", "color"], "circle-stroke-color": "#fff", "circle-stroke-width": 2 } });
      m.addLayer({ id: "res-heading", type: "symbol", source: "res", filter: ["has", "heading"],
        layout: { "icon-image": "arrow", "icon-size": 0.6, "icon-rotate": ["get", "heading"], "icon-rotation-alignment": "map", "icon-offset": [0, -22], "icon-allow-overlap": true } });
      addIncidents(m, latest.current.points.length > CLUSTER_ABOVE);
      ready.current = true;
      sync();
      fitRoute();
    });
    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false });
    const hover = ["pts", "res", "hosp", "pts-cluster"];
    m.on("mouseenter", hover, (e: MapLayerMouseEvent) => {
      m.getCanvas().style.cursor = "pointer";
      const f = e.features?.[0];
      if (f) popup.setLngLat(e.lngLat).setText(f.properties.point_count ? `${f.properties.point_count} incidents: zoom in` : String(f.properties.label)).addTo(m);
    });
    m.on("mouseleave", hover, () => ((m.getCanvas().style.cursor = ""), popup.remove()));
    m.on("click", "pts", (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.properties.id;
      if (id != null) latest.current.onPick?.(Number(id));
    });
    m.on("click", "pts-cluster", (e: MapLayerMouseEvent) => m.easeTo({ center: e.lngLat, zoom: m.getZoom() + 2 }));
    map.current = m;
    return () => {
      ready.current = false;
      staleMarkers.current.forEach((mk) => mk.remove());
      m.remove();
    };
  }, []);

  function sync() {
    const m = map.current;
    if (!m || !ready.current) return;
    const cur = latest.current;
    if ((cur.points.length > CLUSTER_ABOVE) !== clustered.current) addIncidents(m, cur.points.length > CLUSTER_ABOVE);
    (m.getSource("pts") as GeoJSONSource).setData(toGeo(cur.points));
    // Heading from the last two positions; kept when the unit stands still.
    for (const p of cur.resources) {
      const prev = last.current.get(p.id);
      const moved = prev && (Math.abs(prev.p.lat - p.lat) > 3e-5 || Math.abs(prev.p.lon - p.lon) > 3e-5);
      last.current.set(p.id, { p, heading: moved ? bearing(prev.p, p) : prev?.heading });
    }
    (m.getSource("res") as GeoJSONSource).setData(toGeo(cur.resources, (p) => {
      const h = last.current.get(p.id)?.heading;
      return { stale: !!p.stale, ...(h == null || p.stale ? {} : { heading: h }) };
    }));
    (m.getSource("hosp") as GeoJSONSource).setData(toGeo(cur.hospitals, (p) => ({ tag: p.tag ?? "unknown" })));
    (m.getSource("route") as GeoJSONSource).setData(toLine(cur.route));
    (m.getSource("reach") as GeoJSONSource).setData(toSegs(cur.reach));
    m.setPaintProperty("pts", "circle-radius", ["case", ["==", ["get", "id"], cur.selected ?? -1], 11, 8]);
    const vis = (on: boolean) => (on ? "visible" : "none");
    ["res", "res-ring", "res-heading"].forEach((l) => m.setLayoutProperty(l, "visibility", vis(cur.layers.units)));
    m.setLayoutProperty("hosp", "visibility", vis(cur.layers.hospitals));
    (m.getSource("cam") as GeoJSONSource).setData(toGeo(cur.cameras, (p) => ({ heading: p.heading ?? 0 })));
    ["cam", "cam-view"].forEach((l) => m.setLayoutProperty(l, "visibility", vis(cur.layers.cameras)));
    m.setLayoutProperty("route", "visibility", vis(cur.layers.routes));
    // Age labels on stale units: the last known position is shown, never as live.
    staleMarkers.current.forEach((mk) => mk.remove());
    staleMarkers.current = !cur.layers.units ? [] : cur.resources.filter((p) => p.stale).map((p) => {
      const d = document.createElement("div");
      d.className = "stale-tag";
      d.textContent = p.stale!;
      return new maplibregl.Marker({ element: d, offset: [0, 22] }).setLngLat([p.lon, p.lat]).addTo(m);
    });
  }
  useEffect(sync, [points, resources, hospitals, route, reach, cameras, selected, layers]);

  function fitRoute() {
    const r = latest.current.route;
    if (!map.current || !ready.current || !r?.length) return;
    const b = r.reduce((acc, c) => acc.extend(c), new maplibregl.LngLatBounds(r[0], r[0]));
    map.current.fitBounds(b, { padding: 40, maxZoom: 15, duration: 0 });
  }
  useEffect(fitRoute, [route]);
  useEffect(() => {
    if (following && follow && map.current) map.current.easeTo({ center: [follow.lon, follow.lat], duration: 500 });
  }, [following, follow?.lat, follow?.lon]);

  useEffect(() => {
    const m = map.current;
    if (!m || !ready.current) return;
    if (three) {
      if (!m.getSource("bld")) m.addSource("bld", { type: "vector", url: BUILDINGS });
      // Under the reach line, so routes and markers stay on top.
      if (!m.getLayer("bld")) m.addLayer({ id: "bld", type: "fill-extrusion", source: "bld", "source-layer": "building", minzoom: 13,
        paint: { "fill-extrusion-color": "#b8bcc2", "fill-extrusion-height": ["coalesce", ["get", "render_height"], 6],
          "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0], "fill-extrusion-opacity": 0.75 } }, "reach");
      m.easeTo({ pitch: 55, bearing: -20, zoom: Math.max(m.getZoom(), 15), duration: 800 });
    } else {
      if (m.getLayer("bld")) m.removeLayer("bld");
      if (m.getSource("bld")) m.removeSource("bld");
      m.easeTo({ pitch: 0, bearing: 0, duration: 500 });
    }
  }, [three]);

  const toggle = (k: keyof Layers) => setLayers((l) => ({ ...l, [k]: !l[k] }));
  return (
    <div className={`map-wrap${small ? " small" : ""}`}>
      <div ref={el} className={`map${small ? " small" : ""}`} role="region" aria-label="Incident map" />
      {etaChip && <span className="map-eta chip state">{etaChip}</span>}
      <div className="map-tools">
        {follow && <button type="button" className={following ? "" : "secondary"} aria-pressed={following} onClick={() => setFollowing((f) => !f)}>{following ? "Following" : "Follow"} {follow.label}</button>}
        {!small && (["units", "hospitals", "routes", ...(cameras.length ? ["cameras" as const] : [])] as const).map((k) => (
          <label key={k} className="pick small"><input type="checkbox" checked={layers[k]} onChange={() => toggle(k)} /> {k}</label>
        ))}
        {!small && <button type="button" className={three ? "" : "secondary"} aria-pressed={three} onClick={() => setThree((t) => !t)} title="Tilt the map and show buildings (needs internet)">3D</button>}
      </div>
      <details className="map-legend small">
        <summary>Legend</summary>
        <div><span className="dot" style={{ background: "#d55e00" }} /> P1 <span className="dot" style={{ background: "#e69f00" }} /> P2 <span className="dot" style={{ background: "#0072b2" }} /> P3 <span className="dot" style={{ background: "#9ca3af" }} /> not set: incidents</div>
        <div><span className="dot" style={{ background: "#333" }} /> group of incidents (above {CLUSTER_ABOVE}); click to zoom</div>
        <div>Small dots: units, coloured by GPS age; ▲ heading; pink ring and age: stale, last known position</div>
        <div>Hospitals (sample data): {(Object.keys(TAG_COLOR) as (keyof typeof TAG_COLOR)[]).map((k) => <span key={k} style={{ color: TAG_COLOR[k], fontWeight: 700 }}> ✚ {k}</span>)}</div>
        <div><span style={{ color: ROUTE, fontWeight: 700 }}>━</span> route, static road speeds, no traffic</div>
        {cameras.length > 0 && <div><span className="dot" style={{ background: "#0072b2" }} /> demo camera (simulated, recorded clip), ▲ view direction; grey: offline</div>}
        {three && <div>3D: grey blocks are buildings from OpenFreeMap (OpenStreetMap data); heights are estimated where unknown. Right-drag to rotate.</div>}
        <div><span style={{ color: "#009e73", fontWeight: 700 }}>━</span> 10-minute reach of the selected unit: no traffic, approximate</div>
      </details>
    </div>
  );
}
