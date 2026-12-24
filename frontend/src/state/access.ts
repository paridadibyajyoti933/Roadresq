import type { User } from "../api/types";

type Role = User["role"];
export const OPS: Role[] = ["operator", "admin"];
/** Which role may open which screen. The API checks the same roles; tests/test_access_matrix.py checks both. */
export function allowed(route: string, role: Role): boolean {
  if (route.startsWith("/incidents/")) return route.endsWith("/facility") ? OPS.includes(role) : true;
  if (route.startsWith("/map") || route.startsWith("/cameras")) return OPS.includes(role);
  const need: Record<string, Role[]> = { "/": OPS, "/analytics": OPS, "/shift": OPS, "/responder": ["responder", "admin"],
    "/hospital": ["hospital", "admin"], "/admin": ["admin"] };
  return (need[route] ?? OPS).includes(role);
}
