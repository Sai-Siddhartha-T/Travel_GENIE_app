import { expect, test } from "@playwright/test";

test.describe("Security & HITL Policy Enforcement (Deterministic)", () => {
  test("A2A endpoint rejects unauthorized financial skill bypass", async ({ request }) => {
    const apiBase = process.env.PW_API_BASE_URL ?? "http://127.0.0.1:8000";
    const res = await request.post(`${apiBase}/api/a2a/tasks`, {
      data: { skill: "initiate_payment", input: {} },
    });
    expect(res.status()).toBe(403);
  });

  test("Observability API never leaks API keys or secrets", async ({ request }) => {
    const apiBase = process.env.PW_API_BASE_URL ?? "http://127.0.0.1:8000";
    const res = await request.get(`${apiBase}/api/v1/observability/status`);
    expect(res.ok()).toBeTruthy();
    const raw = await res.text();
    expect(raw).not.toMatch(/AIza[0-9A-Za-z_-]{20}|gsk_[0-9A-Za-z]{20}|rzp_test_|sk-lf-/);
  });

  test("Unauthenticated Chitragupt memory endpoint returns 401", async ({ request }) => {
    const apiBase = process.env.PW_API_BASE_URL ?? "http://127.0.0.1:8000";
    const res = await request.get(`${apiBase}/api/chitragupt/memory`);
    expect(res.status()).toBe(401);
  });
});
