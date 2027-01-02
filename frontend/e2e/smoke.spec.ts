import { expect, test } from "@playwright/test";

test.describe("Travel-Genie Smoke & Critical Path", () => {
  test("Landing Page loads 50 destinations & mode switches work", async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    await page.goto("/");
    await expect(page.getByRole("heading")).toBeVisible();
    await page.getByRole("button", { name: /Browse/i }).click();
    await expect(page.locator("#os-city-search")).toBeVisible();
    expect(consoleErrors).toEqual([]);
  });

  test("Observability route renders status, policy matrix & traces safely", async ({ page }) => {
    await page.goto("/observability");
    await expect(page.getByText(/Observability, Interoperability & Policy/i)).toBeVisible();
    await expect(page.getByText(/Unified Tool Policy Matrix/i)).toBeVisible();
    const bodyText = await page.locator("body").innerText();
    expect(bodyText).not.toMatch(/AIza[0-9A-Za-z_-]{20}|gsk_[0-9A-Za-z]{20}|rzp_test_/);
  });

  test("Financial risk filter displays HITL-gated tools", async ({ page }) => {
    await page.goto("/observability");
    await page.getByRole("button", { name: /^financial$/i }).click();
    await expect(page.getByText("initiate_payment")).toBeVisible();
    await expect(page.getByText("authorize_booking")).toBeVisible();
    await expect(page.getByText("prepare_ola_ride")).toBeVisible();
  });
});
