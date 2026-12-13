import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./hooks/useAuth";
import { ThemeProvider } from "./hooks/useTheme";
import { ToastProvider } from "./hooks/useToast";
import {
  AdminAssessmentsPage,
  AdminAuditLogsPage,
  AdminBookingsPage,
  AdminCoachApprovalsPage,
  AdminCompaniesPage,
  AdminDashboardPage,
  AdminJobRolesPage,
  AdminQuestionsPage,
  AdminReportsPage,
  AdminResourcesPage,
  AdminSettingsPage,
  AdminUsersPage,
} from "./pages/admin/AdminPages";
import {
  CoachAvailabilityPage,
  CoachAssignmentsPage,
  CoachBookingsPage,
  CoachDashboardPage,
  CoachEvaluationsPage,
  CoachProfilePage,
  CoachResumeReviewsPage,
  CoachStudentsPage,
} from "./pages/coach/CoachPages";
import {
  AboutPage,
  CoachApplyPage,
  ForgotPasswordPage,
  LandingPage,
  LoginPage,
  RegisterPage,
  ResetPasswordPage,
} from "./pages/public/PublicPages";
import {
  AssessmentAttemptPage,
  AssessmentCataloguePage,
  AssessmentResultPage,
} from "./pages/student/AssessmentPages";
import { CodingWorkspacePage } from "./pages/student/CodingWorkspacePage";
import {
  CoachDetailsBookingPage,
  CoachDirectoryPage,
  MockInterviewWorkspacePage,
  StudentCoachingHistoryPage,
  StudentFeedbackPage,
} from "./pages/student/MockInterviewAndCoachingPages";
import {
  CompanyPrepPage,
  JobRolePrepPage,
  StudyPlannerPage,
} from "./pages/student/PlannerCompaniesRolesPages";
import {
  BookmarksPage,
  PracticeWorkspacePage,
  QuestionBankPage,
  RevisionQueuePage,
} from "./pages/student/QuestionBankAndPracticePages";
import {
  AchievementsPage,
  NotificationsPage,
  PerformanceAnalyticsPage,
  ResourceLibraryPage,
  ResumeManagementPage,
  StudentProfilePage,
  StudentSettingsPage,
} from "./pages/student/ResumeResourcesAnalyticsPages";
import { StudentDashboardPage } from "./pages/student/StudentDashboardPage";
import { ProtectedRoute } from "./routes/ProtectedRoute";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <BrowserRouter>
              <Routes>
                {/* Public Routes */}
                <Route path="/" element={<LandingPage />} />
                <Route path="/about" element={<AboutPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
                <Route path="/coach-apply" element={<CoachApplyPage />} />
                <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                <Route path="/reset-password" element={<ResetPasswordPage />} />

                {/* Student Routes */}
                <Route path="/student/dashboard" element={<ProtectedRoute allowedRoles={["student"]}><StudentDashboardPage /></ProtectedRoute>} />
                <Route path="/student/profile" element={<ProtectedRoute allowedRoles={["student"]}><StudentProfilePage /></ProtectedRoute>} />
                <Route path="/student/questions" element={<ProtectedRoute allowedRoles={["student"]}><QuestionBankPage /></ProtectedRoute>} />
                <Route path="/student/practice" element={<ProtectedRoute allowedRoles={["student"]}><PracticeWorkspacePage /></ProtectedRoute>} />
                <Route path="/student/assessments" element={<ProtectedRoute allowedRoles={["student"]}><AssessmentCataloguePage /></ProtectedRoute>} />
                <Route path="/student/assessments/attempt/:attemptId" element={<ProtectedRoute allowedRoles={["student"]}><AssessmentAttemptPage /></ProtectedRoute>} />
                <Route path="/student/assessments/results/:attemptId" element={<ProtectedRoute allowedRoles={["student"]}><AssessmentResultPage /></ProtectedRoute>} />
                <Route path="/student/coding" element={<ProtectedRoute allowedRoles={["student"]}><CodingWorkspacePage /></ProtectedRoute>} />
                <Route path="/student/coding/:problemId" element={<ProtectedRoute allowedRoles={["student"]}><CodingWorkspacePage /></ProtectedRoute>} />
                <Route path="/student/interviews" element={<ProtectedRoute allowedRoles={["student"]}><MockInterviewWorkspacePage /></ProtectedRoute>} />
                <Route path="/student/coaches" element={<ProtectedRoute allowedRoles={["student"]}><CoachDirectoryPage /></ProtectedRoute>} />
                <Route path="/student/coaches/:coachId" element={<ProtectedRoute allowedRoles={["student"]}><CoachDetailsBookingPage /></ProtectedRoute>} />
                <Route path="/student/coaching" element={<ProtectedRoute allowedRoles={["student"]}><StudentCoachingHistoryPage /></ProtectedRoute>} />
                <Route path="/student/feedback" element={<ProtectedRoute allowedRoles={["student"]}><StudentFeedbackPage /></ProtectedRoute>} />
                <Route path="/student/planner" element={<ProtectedRoute allowedRoles={["student"]}><StudyPlannerPage /></ProtectedRoute>} />
                <Route path="/student/companies" element={<ProtectedRoute allowedRoles={["student"]}><CompanyPrepPage /></ProtectedRoute>} />
                <Route path="/student/roles" element={<ProtectedRoute allowedRoles={["student"]}><JobRolePrepPage /></ProtectedRoute>} />
                <Route path="/student/resumes" element={<ProtectedRoute allowedRoles={["student"]}><ResumeManagementPage /></ProtectedRoute>} />
                <Route path="/student/resources" element={<ProtectedRoute allowedRoles={["student"]}><ResourceLibraryPage /></ProtectedRoute>} />
                <Route path="/student/analytics" element={<ProtectedRoute allowedRoles={["student"]}><PerformanceAnalyticsPage /></ProtectedRoute>} />
                <Route path="/student/bookmarks" element={<ProtectedRoute allowedRoles={["student"]}><BookmarksPage /></ProtectedRoute>} />
                <Route path="/student/revision" element={<ProtectedRoute allowedRoles={["student"]}><RevisionQueuePage /></ProtectedRoute>} />
                <Route path="/student/achievements" element={<ProtectedRoute allowedRoles={["student"]}><AchievementsPage /></ProtectedRoute>} />
                <Route path="/student/notifications" element={<ProtectedRoute allowedRoles={["student"]}><NotificationsPage /></ProtectedRoute>} />
                <Route path="/student/settings" element={<ProtectedRoute allowedRoles={["student"]}><StudentSettingsPage /></ProtectedRoute>} />

                {/* Coach Routes */}
                <Route path="/coach/dashboard" element={<ProtectedRoute allowedRoles={["coach"]}><CoachDashboardPage /></ProtectedRoute>} />
                <Route path="/coach/profile" element={<ProtectedRoute allowedRoles={["coach"]}><CoachProfilePage /></ProtectedRoute>} />
                <Route path="/coach/availability" element={<ProtectedRoute allowedRoles={["coach"]}><CoachAvailabilityPage /></ProtectedRoute>} />
                <Route path="/coach/requests" element={<ProtectedRoute allowedRoles={["coach"]}><CoachBookingsPage onlyRequests /></ProtectedRoute>} />
                <Route path="/coach/sessions" element={<ProtectedRoute allowedRoles={["coach"]}><CoachBookingsPage /></ProtectedRoute>} />
                <Route path="/coach/students" element={<ProtectedRoute allowedRoles={["coach"]}><CoachStudentsPage /></ProtectedRoute>} />
                <Route path="/coach/evaluations" element={<ProtectedRoute allowedRoles={["coach"]}><CoachEvaluationsPage /></ProtectedRoute>} />
                <Route path="/coach/resume-reviews" element={<ProtectedRoute allowedRoles={["coach"]}><CoachResumeReviewsPage /></ProtectedRoute>} />
                <Route path="/coach/assignments" element={<ProtectedRoute allowedRoles={["coach"]}><CoachAssignmentsPage /></ProtectedRoute>} />
                <Route path="/coach/notifications" element={<ProtectedRoute allowedRoles={["coach"]}><NotificationsPage /></ProtectedRoute>} />

                {/* Administrator Routes */}
                <Route path="/admin/dashboard" element={<ProtectedRoute allowedRoles={["admin"]}><AdminDashboardPage /></ProtectedRoute>} />
                <Route path="/admin/users" element={<ProtectedRoute allowedRoles={["admin"]}><AdminUsersPage /></ProtectedRoute>} />
                <Route path="/admin/coach-approvals" element={<ProtectedRoute allowedRoles={["admin"]}><AdminCoachApprovalsPage /></ProtectedRoute>} />
                <Route path="/admin/questions" element={<ProtectedRoute allowedRoles={["admin"]}><AdminQuestionsPage /></ProtectedRoute>} />
                <Route path="/admin/assessments" element={<ProtectedRoute allowedRoles={["admin"]}><AdminAssessmentsPage /></ProtectedRoute>} />
                <Route path="/admin/companies" element={<ProtectedRoute allowedRoles={["admin"]}><AdminCompaniesPage /></ProtectedRoute>} />
                <Route path="/admin/roles" element={<ProtectedRoute allowedRoles={["admin"]}><AdminJobRolesPage /></ProtectedRoute>} />
                <Route path="/admin/resources" element={<ProtectedRoute allowedRoles={["admin"]}><AdminResourcesPage /></ProtectedRoute>} />
                <Route path="/admin/bookings" element={<ProtectedRoute allowedRoles={["admin"]}><AdminBookingsPage /></ProtectedRoute>} />
                <Route path="/admin/reports" element={<ProtectedRoute allowedRoles={["admin"]}><AdminReportsPage /></ProtectedRoute>} />
                <Route path="/admin/audit-logs" element={<ProtectedRoute allowedRoles={["admin"]}><AdminAuditLogsPage /></ProtectedRoute>} />
                <Route path="/admin/settings" element={<ProtectedRoute allowedRoles={["admin"]}><AdminSettingsPage /></ProtectedRoute>} />

                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </BrowserRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
