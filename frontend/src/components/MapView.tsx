import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, MapLayerMouseEvent } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef } from "react";

export interface MapPoint {
  id: number;
  lat: number;
  lon: number;
  color: string;
  label: string;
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
  layers: [{ id: "osm", type: "raster", source: "osm" }],
};
const NONE: MapPoint[] = [];
const CENTER: [number, number] = [85.84, 20.36]; // between Bhubaneswar and Cuttack

const toGeo = (pts: MapPoint[]) => ({
  type: "FeatureCollection" as const,
  features: pts.map((p) => ({
    type: "Feature" as const,
    id: p.id,
    geometry: { type: "Point" as const, coordinates: [p.lon, p.lat] },
    properties: { id: p.id, color: p.color, label: p.label },
  })),
});

const toLine = (route: [number, number][] | null) => ({
  type: "FeatureCollection" as const,
  features: route ? [{ type: "Feature" as const, properties: {}, geometry: { type: "LineString" as const, coordinates: route } }] : [],
});

/** OSM raster map: incidents (large circles), resources (small, white edge) and one route line. Tiles need internet; the rest of the app does not. */
export function MapView({ points, resources = NONE, route = null, selected, onPick, small, zoom = 10.5 }: {
  points: MapPoint[];
  resources?: MapPoint[];
  route?: [number, number][] | null; // [lon, lat], drawn under the markers
  selected?: number | null;
  onPick?: (id: number) => void;
  small?: boolean;
  zoom?: number;
}) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const ready = useRef(false);
  const latest = useRef({ points, resources, route, selected, onPick });
  latest.current = { points, resources, route, selected, onPick };

  useEffect(() => {
    const center: [number, number] = points.length === 1 ? [points[0].lon, points[0].lat] : CENTER;
    const m = new maplibregl.Map({ container: el.current!, style: STYLE, center, zoom });
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    m.on("load", () => {
      m.addSource("route", { type: "geojson", data: toLine(null) });
      m.addLayer({ id: "route", type: "line", source: "route", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": "#0b3d91", "line-width": 5, "line-opacity": 0.8 } });
      m.addSource("res", { type: "geojson", data: toGeo([]) });
      m.addLayer({ id: "res", type: "circle", source: "res", paint: { "circle-radius": 6, "circle-color": ["get", "color"], "circle-stroke-color": "#fff", "circle-stroke-width": 2 } });
      m.addSource("pts", { type: "geojson", data: toGeo(latest.current.points) });
      m.addLayer({
        id: "pts",
        type: "circle",
        source: "pts",
        paint: {
          "circle-radius": ["case", ["==", ["get", "id"], latest.current.selected ?? -1], 11, 8],
          "circle-color": ["get", "color"],
          "circle-stroke-color": "#111",
          "circle-stroke-width": 2,
        },
      });
      ready.current = true;
      sync();
      fitRoute();
    });
    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false });
    m.on("mouseenter", ["pts", "res"], (e: MapLayerMouseEvent) => {
      m.getCanvas().style.cursor = "pointer";
      const f = e.features?.[0];
      if (f) popup.setLngLat(e.lngLat).setText(String(f.properties.label)).addTo(m);
    });
    m.on("mouseleave", ["pts", "res"], () => {
      m.getCanvas().style.cursor = "";
      popup.remove();
    });
    m.on("click", "pts", (e: MapLayerMouseEvent) => {
      const id = e.features?.[0]?.properties.id;
      if (id != null) latest.current.onPick?.(Number(id));
    });
    map.current = m;
    return () => {
      ready.current = false;
      m.remove();
    };
  }, []);

  function sync() {
    const m = map.current;
    if (!m || !ready.current) return;
    (m.getSource("pts") as GeoJSONSource).setData(toGeo(latest.current.points));
    (m.getSource("res") as GeoJSONSource).setData(toGeo(latest.current.resources));
    (m.getSource("route") as GeoJSONSource).setData(toLine(latest.current.route));
    m.setPaintProperty("pts", "circle-radius", ["case", ["==", ["get", "id"], latest.current.selected ?? -1], 11, 8]);
  }
  useEffect(sync, [points, resources, route, selected]);

  function fitRoute() {
    const r = latest.current.route;
    if (!map.current || !ready.current || !r?.length) return;
    const b = r.reduce((acc, c) => acc.extend(c), new maplibregl.LngLatBounds(r[0], r[0]));
    map.current.fitBounds(b, { padding: 40, maxZoom: 15, duration: 0 });
  }
  useEffect(fitRoute, [route]);

  return <div ref={el} className={`map${small ? " small" : ""}`} role="region" aria-label="Incident map" />;
}
