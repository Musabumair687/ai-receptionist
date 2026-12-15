import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 375, height: 667 }, isMobile: true, hasTouch: true });

test("opens on mobile, retries safely, and restores the previous messages", async ({ page }) => {
  const requests: string[] = [];
  const saved: Array<{id: string; author_kind: "contact" | "assistant"; content: string}> = [];
  await page.route("**/api/v1/widget/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/branding")) {
      return route.fulfill({ json: {
        clinic_name: "Example Clinic", assistant_name: "Reception", welcome: "How can I help?",
        color: "#0f766e", position: "right", logo_path: "",
      } });
    }
    if (path.endsWith("/messages") && route.request().method() === "POST") {
      const { request_id, message } = route.request().postDataJSON();
      requests.push(request_id);
      if (requests.length === 1) return route.fulfill({ status: 503 });
      saved.push(
        { id: "visitor-message", author_kind: "contact", content: message },
        { id: "assistant-message", author_kind: "assistant", content: "Hello! How can I help you today?" },
      );
    }
    return route.fulfill({ json: saved });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Chat with us" }).click();
  const panel = page.getByRole("dialog");
  await expect(panel).toBeInViewport({ ratio: 1 });
  await expect(panel.getByText("Example Clinic")).toBeVisible();
  await panel.getByRole("textbox", { name: "Message" }).fill("Hi");
  await panel.getByRole("button", { name: "Send" }).click();
  await expect(panel.getByRole("alert")).toContainText("retry");
  await panel.getByRole("button", { name: "Retry" }).click();
  await expect(panel.getByText("Hello! How can I help you today?")).toBeVisible();
  expect(requests).toHaveLength(2);
  expect(requests[0]).toBe(requests[1]);

  await page.reload();
  await page.getByRole("button", { name: "Chat with us" }).click();
  await expect(panel.getByText("Hello! How can I help you today?")).toBeVisible();
  await panel.getByRole("button", { name: "Minimize chat" }).click();
  await expect(page.getByRole("button", { name: "Chat with us" })).toBeFocused();
});
