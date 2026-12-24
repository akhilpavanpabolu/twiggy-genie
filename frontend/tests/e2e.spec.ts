import { test, expect } from "@playwright/test";

test.describe("Twiggy Genie End-to-End Browser Flows", () => {
  test("invalid login shows error, then signup, login, chat, search, cart edit, preview, confirm, place, and track order", async ({
    page,
  }) => {
    const uniqueEmail = `e2e_${Date.now()}@twiggy-test.local`;

    await page.goto("/");

    // 1. Error handling for invalid login
    await page.getByPlaceholder("you@example.com").fill("nonexistent@twiggy-test.local");
    await page.getByPlaceholder("••••••••").fill("WrongPass123");
    await page.locator("form button[type='submit']").click();
    await expect(page.getByText(/Invalid email or password/i)).toBeVisible();

    // 2. User signup
    await page.getByRole("button", { name: "Create Account" }).click();
    await page.getByPlaceholder("Asha Rao").fill("E2E Tester");
    await page.getByPlaceholder("you@example.com").fill(uniqueEmail);
    await page.getByPlaceholder("••••••••").fill("SecurePass123!");
    await page.locator("form button[type='submit']").click();

    await expect(page.getByText(/Your cravings\. Your AI\. Your food\./i)).toBeVisible();
    await expect(page.getByText(/Featured Restaurants in/i)).toBeVisible();

    // Toggle dark mode and back to light mode
    await page.getByRole("button", { name: "Switch to dark mode" }).click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.getByRole("button", { name: "Switch to light mode" }).click();
    await expect(page.locator("html")).not.toHaveClass(/dark/);
    const heroImg = page.locator("img[src='/images/food/hero-feast.jpg']").first();
    await expect(heroImg).toBeVisible();
    const loaded = await heroImg.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth > 0);
    expect(loaded).toBe(true);

    // 3. Logout and Login
    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page.locator("form").getByRole("button", { name: "Sign In" })).toBeVisible();

    await page.getByPlaceholder("you@example.com").fill(uniqueEmail);
    await page.getByPlaceholder("••••••••").fill("SecurePass123!");
    await page.locator("form button[type='submit']").click();
    await expect(page.getByText(/AI Food Concierge/i)).toBeVisible();

    // 4. Chat message submission, AI response, restaurant & dish search
    const chatInput = page.getByPlaceholder(/Ask Genie:/i);
    await chatInput.fill("order something spicy under 350 that arrives in 35 minutes, no peanuts");
    await page.getByRole("button", { name: "Send message" }).click();

    // Wait for tool trace & AI response
    await expect(page.getByText(/Genie Tool Trace/i)).toBeVisible({ timeout: 30_000 });

    // Confirm order is NOT placed yet (confirmation gate)
    await expect(page.getByText(/Order #/i)).not.toBeVisible();

    // 5. Add dish to cart / verify CartPanel populated
    await expect(page.getByRole("heading", { name: "Your Cart" })).toBeVisible();
    const addBtn = page.getByRole("button", { name: /^Add$/ }).first();
    if (await addBtn.isVisible().catch(() => false)) {
      await addBtn.click();
    }
    await expect(page.getByText(/All items verified safe/i)).toBeVisible();

    // 6. Cart modification (+ quantity -> triggers budget guardrail, then - quantity back to 1)
    const increaseBtn = page.getByRole("button", { name: "Increase quantity" });
    await expect(increaseBtn).toBeVisible();
    await increaseBtn.click();
    await expect(page.getByText(/exceeds your budget/i)).toBeVisible();

    const decreaseBtn = page.getByRole("button", { name: "Decrease quantity" });
    await decreaseBtn.click();
    await expect(page.getByText(/All items verified safe/i)).toBeVisible();

    // 7. Order preview
    const previewBtn = page.getByRole("button", { name: /Preview & Verify Order/i });
    await expect(previewBtn).toBeVisible();
    await previewBtn.click();

    await expect(page.getByText(/Confirmation ready for/i)).toBeVisible();

    // 8. Explicit confirmation & successful order placement
    const confirmBtn = page.getByRole("button", { name: /Confirm & Place Order/i });
    await expect(confirmBtn).toBeVisible();
    await confirmBtn.click();

    // Order badge appears in header
    await expect(page.getByText(/Order #[a-f0-9]+ · PLACED/i)).toBeVisible();

    // 9. Order tracking modal
    await page.getByRole("button", { name: /Orders & Tracking/i }).click();
    await expect(page.getByText(/Live order status updates automatically/i)).toBeVisible();
    await expect(page.getByText("PLACED").first()).toBeVisible();
  });

  test("error handling: backend rejects closed restaurant and diet violation", async ({
    request,
  }) => {
    const tokenRes = await request.post("http://127.0.0.1:8000/api/eval/token", {
      data: { diet: "veg", allergens: ["peanuts"], city: "Bengaluru", budget: 500 },
    });
    expect(tokenRes.ok()).toBeTruthy();
    const { token } = await tokenRes.json();

    // Diet violation: D0002 is Chettinad Chicken (nonveg)
    const dietRes = await request.post("http://127.0.0.1:8000/api/cart/items", {
      headers: { Authorization: `Bearer ${token}` },
      data: { dish_id: "D0002", quantity: 1 },
    });
    expect(dietRes.status()).toBe(400);

    // Closed restaurant R013
    const menuRes = await request.get("http://127.0.0.1:8000/api/restaurants/R013/menu", {
      headers: { Authorization: `Bearer ${token}` },
    });
    const menu = await menuRes.json();
    const closedDishId = menu.dishes[0].id;

    const closedRes = await request.post("http://127.0.0.1:8000/api/cart/items", {
      headers: { Authorization: `Bearer ${token}` },
      data: { dish_id: closedDishId, quantity: 1 },
    });
    expect(closedRes.status()).toBe(400);
  });
});
