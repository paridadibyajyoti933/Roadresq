import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "@fontsource/inter/400.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/chakra-petch/600.css";
import "@fontsource/chakra-petch/700.css";
import "./styles/app.css";

// Offline start: the service worker keeps what it serves; files loaded before it took over are added here.
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").then(async () => {
    await navigator.serviceWorker.ready;
    const loaded = performance.getEntriesByType("resource").map((r) => new URL(r.name))
      .filter((u) => u.origin === location.origin && !u.pathname.startsWith("/api")).map((u) => u.href);
    await (await caches.open("roadresq-1")).addAll([...new Set(["/", ...loaded])]);
  }).catch((e) => console.warn("Offline start not available", e));
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
