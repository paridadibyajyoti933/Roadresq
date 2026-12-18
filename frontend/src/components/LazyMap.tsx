import { lazy, Suspense, type ComponentProps } from "react";

// MapLibre is most of the bundle: load it only when a map is on screen.
const MapView = lazy(() => import("./MapView").then((m) => ({ default: m.MapView })));
export function LazyMap(props: ComponentProps<typeof MapView>) {
  return <Suspense fallback={<div className={`map${props.small ? " small" : ""}`} aria-busy="true">Loading map…</div>}><MapView {...props} /></Suspense>;
}
