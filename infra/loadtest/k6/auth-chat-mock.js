import http from "k6/http";
import { check, sleep } from "k6";

const BASE = __ENV.BASE_URL || "http://localhost:8000";
const EMAIL = __ENV.SMOKE_EMAIL || "admin@test.local";
const PASS = __ENV.SMOKE_PASSWORD || "Admin@123456";

export const options = {
  vus: 2,
  duration: "30s",
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<5000"],
  },
};

export function setup() {
  const login = http.post(
    `${BASE}/api/v1/auth/login`,
    JSON.stringify({ email: EMAIL, password: PASS }),
    { headers: { "Content-Type": "application/json" } }
  );
  check(login, { login_ok: (r) => r.status === 200 });
  return { token: login.json("access_token") };
}

export default function (data) {
  const headers = {
    Authorization: `Bearer ${data.token}`,
    "Content-Type": "application/json",
  };

  const conv = http.post(
    `${BASE}/api/v1/conversations`,
    JSON.stringify({ title: "k6 loadtest" }),
    { headers }
  );
  check(conv, { conv_created: (r) => r.status === 201 });
  if (conv.status !== 201) {
    sleep(1);
    return;
  }

  const convId = conv.json("id");
  const msg = http.post(
    `${BASE}/api/v1/conversations/${convId}/messages`,
    JSON.stringify({ content: "k6 ping — reply with one word" }),
    { headers, timeout: "60s" }
  );
  check(msg, { sse_ok: (r) => r.status === 200 });
  sleep(2);
}
