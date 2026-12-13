import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { apiClient } from "../src/api/client";
import { AuthProvider } from "../src/hooks/useAuth";
import { ThemeProvider } from "../src/hooks/useTheme";
import { ToastProvider } from "../src/hooks/useToast";
import { LoginPage } from "../src/pages/public/PublicPages";
import { QuestionBankPage } from "../src/pages/student/QuestionBankAndPracticePages";
import { StudentDashboardPage } from "../src/pages/student/StudentDashboardPage";
import { ProtectedRoute } from "../src/routes/ProtectedRoute";

function renderWithProviders(ui: React.ReactElement, initialEntries = ["/"]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

describe("InterviewPrep Frontend Unit & Integration Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("validates login form inputs and shows validation error on invalid email", async () => {
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("unauthenticated"));
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);

    const submitBtn = await screen.findByRole("button", { name: /Sign In/i });
    await user.click(submitBtn);

    expect(await screen.findByText(/Enter a valid email address/i)).toBeInTheDocument();
  });

  it("redirects unauthenticated user from protected student route to /login", async () => {
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("401"));
    renderWithProviders(
      <Routes>
        <Route path="/login" element={<div>Login Screen</div>} />
        <Route
          path="/student/dashboard"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <div>Secret Student Portal</div>
            </ProtectedRoute>
          }
        />
      </Routes>,
      ["/student/dashboard"]
    );

    expect(await screen.findByText("Login Screen")).toBeInTheDocument();
  });

  it("renders role-specific navigation and student dashboard KPIs from API", async () => {
    vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/auth/me") {
        return {
          data: {
            id: 1,
            email: "student@example.com",
            full_name: "Aarav Student",
            role: "student",
            status: "active",
            timezone: "Asia/Kolkata",
            xp_points: 120,
            current_streak: 4,
            longest_streak: 4,
            leaderboard_opt_in: true,
          },
        } as never;
      }
      if (url.startsWith("/notifications")) {
        return { data: { unread_count: 2, items: [] } } as never;
      }
      if (url === "/analytics/student/dashboard") {
        return {
          data: {
            readiness: {
              overall_score: 74.5,
              measured_components: 3,
              total_components: 5,
              components: [],
              methodology_note: "Normalized across 3 measured components.",
            },
            kpis: {
              total_questions_attempted: 24,
              correct_percentage: 75,
              completed_assessments: 2,
              upcoming_coaching_sessions: 1,
              completed_mock_interviews: 1,
              study_streak: 4,
              xp_points: 120,
              pending_assignments: 0,
              goals_completed: 1,
              goals_total: 2,
            },
            target_interview_date: null,
            upcoming_sessions: [],
            goals: [],
            topic_performance: [],
            weak_topics: [],
            weekly_progress: [{ date: "2026-12-10", attempts: 5 }],
            assessment_trend: [],
            recent_activities: [],
            recommendations: [],
          },
        } as never;
      }
      return { data: { items: [] } } as never;
    });

    renderWithProviders(
      <Routes>
        <Route
          path="/student/dashboard"
          element={
            <ProtectedRoute allowedRoles={["student"]}>
              <StudentDashboardPage />
            </ProtectedRoute>
          }
        />
      </Routes>,
      ["/student/dashboard"]
    );

    expect(await screen.findByText("74.5%")).toBeInTheDocument();
    expect(screen.getByText("Question Bank")).toBeInTheDocument();
    expect(screen.getByText("Study Planner")).toBeInTheDocument();
    expect(screen.queryByText("Coach Approvals")).not.toBeInTheDocument();
  });

  it("supports question bank search and category filtering", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockImplementation(async (url: string) => {
      if (url === "/questions/categories") {
        return {
          data: {
            items: [
              {
                id: 1,
                name: "Technical Preparation",
                slug: "technical-preparation",
                domain_type: "technical",
                topics: [{ id: 10, name: "SQL", slug: "sql" }],
              },
            ],
          },
        } as never;
      }
      return {
        data: {
          items: [
            {
              id: 101,
              title: "WHERE vs HAVING Clause",
              description: "Explain SQL filtering.",
              category_id: 1,
              topic_id: 10,
              topic_name: "SQL",
              question_type: "mcq",
              difficulty: "easy",
              expected_time_seconds: 60,
              max_marks: 1,
              job_role_tags: [],
              tags: [],
              status: "published",
              is_bookmarked: false,
              options: [],
            },
          ],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
        },
      } as never;
    });

    const user = userEvent.setup();
    renderWithProviders(<QuestionBankPage />);

    expect(await screen.findByText("WHERE vs HAVING Clause")).toBeInTheDocument();
    const searchInput = screen.getByPlaceholderText(/Search questions/i);
    await user.type(searchInput, "HAVING");

    await waitFor(() => {
      expect(getSpy).toHaveBeenCalledWith(expect.stringContaining("search=HAVING"));
    });
  });

  it("displays API error message cleanly when login fails", async () => {
    vi.spyOn(apiClient, "get").mockRejectedValue(new Error("unauthenticated"));
    vi.spyOn(apiClient, "post").mockRejectedValue({
      isAxiosError: true,
      response: { data: { error: { message: "Invalid email or password" } } },
    });
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);

    await user.type(screen.getByLabelText(/Email Address/i), "bad@example.com");
    await user.type(screen.getByLabelText(/Password/i), "WrongPass123");
    await user.click(screen.getByRole("button", { name: /Sign In/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/Invalid email or password|Sign in failed/i);
  });
});
