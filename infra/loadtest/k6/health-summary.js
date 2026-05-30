import http from "k6/http";
import { check, sleep } from "k6";

// Smoke (default): availability only — 0% errors, status not down.
// Full SLO: K6_SLO=1 enforces p95<500ms (needs prod-like backend, no cold DB/LLM).
const sloMode = (__ENV.K6_SLO || "") === "1";

export const options = {
  vus: 5,
  duration: "30s",
  thresholds: {
    http_req_failed: ["rate<0.01"],
    ...(sloMode ? { http_req_duration: ["p(95)<500"] } : {}),
  },
};

const BASE = __ENV.BASE_URL || "http://localhost:8000";

export default function () {
  const res = http.get(`${BASE}/health/summary`);
  check(res, {
    "status is 200": (r) => r.status === 200,
    "overall not down": (r) => {
      try {
        return r.json("status") !== "down";
      } catch {
        return false;
      }
    },
  });
  sleep(1);
}
