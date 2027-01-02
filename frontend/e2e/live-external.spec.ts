import { expect, test } from "@playwright/test";

const LIVE = process.env.PW_LIVE_EXTERNAL === "true";

test.describe("Opt-in Live External Integrations", () => {
  test.skip(!LIVE, "Set PW_LIVE_EXTERNAL=true to run paid/live external integration checks");

  test("A2A AgentCard live schema check", async ({ request }) => {
    const apiBase = process.env.PW_API_BASE_URL ?? "http://127.0.0.1:8000";
    const res = await request.get(`${apiBase}/.well-known/agent.json`);
    expect(res.ok()).toBeTruthy();
    const body = await res.json();
    expect(body.protocolVersion).toBe("1.4.0");
  });
});
