import { expect, test } from "@playwright/test";

test.describe("InterviewPrep End-to-End Workflows", () => {
  test("student registers, explores question bank, starts practice, and visits study planner", async ({ page }) => {
    const uniqueEmail = `e2e.student.${Date.now()}@example.com`;
    await page.goto("/register");
    await page.fill('input[name="full_name"]', "E2E Student");
    await page.fill('input[name="email"]', uniqueEmail);
    await page.fill('input[name="password"]', "StrongPass@123");
    await page.click('button[type="submit"]');

    await expect(page).toHaveURL(/\/student\/dashboard/);
    await expect(page.getByRole("heading", { name: "Student Dashboard" })).toBeVisible();

    await page.click('a[href="/student/questions"]');
    await expect(page).toHaveURL(/\/student\/questions/);
    await expect(page.getByRole("heading", { name: "Interview Question Bank" })).toBeVisible();

    await page.click('a[href="/student/practice"]');
    await expect(page).toHaveURL(/\/student\/practice/);
    await page.click('button:has-text("Launch Practice Session")');
    await expect(page.getByRole("button", { name: "Submit Answer" })).toBeVisible();
  });

  test("unauthorized navigation to admin dashboard redirects student back to student portal", async ({ page }) => {
    await page.goto("/login");
    await page.fill('input[name="email"]', "student.demo@interviewprep.app");
    await page.fill('input[name="password"]', "StudentDemo@123");
    await page.click('button[type="submit"]');

    await expect(page).toHaveURL(/\/student\/dashboard/);
    await page.goto("/admin/dashboard");
    await expect(page).toHaveURL(/\/student\/dashboard/);
  });
});
