import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Award,
  BarChart3,
  Bell,
  Bookmark,
  BookOpen,
  Briefcase,
  Building2,
  Calendar,
  CalendarCheck,
  CheckSquare,
  ClipboardCheck,
  Code2,
  FileText,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  Settings,
  ShieldCheck,
  Sun,
  UserCheck,
  UserCircle,
  Users,
  Video,
  X,
} from "lucide-react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { apiClient } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";

interface NavItem {
  label: string;
  to: string;
  icon: React.ReactNode;
}

const STUDENT_NAV: NavItem[] = [
  { label: "Dashboard", to: "/student/dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
  { label: "Question Bank", to: "/student/questions", icon: <BookOpen className="h-4 w-4" /> },
  { label: "Practice", to: "/student/practice", icon: <CheckSquare className="h-4 w-4" /> },
  { label: "Assessments", to: "/student/assessments", icon: <ClipboardCheck className="h-4 w-4" /> },
  { label: "Coding & SQL", to: "/student/coding", icon: <Code2 className="h-4 w-4" /> },
  { label: "Mock Interviews", to: "/student/interviews", icon: <Video className="h-4 w-4" /> },
  { label: "Coaches", to: "/student/coaches", icon: <Users className="h-4 w-4" /> },
  { label: "Coaching & History", to: "/student/coaching", icon: <CalendarCheck className="h-4 w-4" /> },
  { label: "Feedback Reports", to: "/student/feedback", icon: <MessageSquare className="h-4 w-4" /> },
  { label: "Study Planner", to: "/student/planner", icon: <Calendar className="h-4 w-4" /> },
  { label: "Companies", to: "/student/companies", icon: <Building2 className="h-4 w-4" /> },
  { label: "Job Roles", to: "/student/roles", icon: <Briefcase className="h-4 w-4" /> },
  { label: "Resumes", to: "/student/resumes", icon: <FileText className="h-4 w-4" /> },
  { label: "Resource Library", to: "/student/resources", icon: <BookOpen className="h-4 w-4" /> },
  { label: "Analytics", to: "/student/analytics", icon: <BarChart3 className="h-4 w-4" /> },
  { label: "Bookmarks", to: "/student/bookmarks", icon: <Bookmark className="h-4 w-4" /> },
  { label: "Revision Queue", to: "/student/revision", icon: <RefreshCw className="h-4 w-4" /> },
  { label: "Achievements", to: "/student/achievements", icon: <Award className="h-4 w-4" /> },
  { label: "Profile", to: "/student/profile", icon: <UserCircle className="h-4 w-4" /> },
  { label: "Settings", to: "/student/settings", icon: <Settings className="h-4 w-4" /> },
];

const COACH_NAV: NavItem[] = [
  { label: "Coach Dashboard", to: "/coach/dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
  { label: "Availability", to: "/coach/availability", icon: <Calendar className="h-4 w-4" /> },
  { label: "Booking Requests", to: "/coach/requests", icon: <CalendarCheck className="h-4 w-4" /> },
  { label: "Sessions & History", to: "/coach/sessions", icon: <Video className="h-4 w-4" /> },
  { label: "My Students", to: "/coach/students", icon: <Users className="h-4 w-4" /> },
  { label: "Evaluations", to: "/coach/evaluations", icon: <ClipboardCheck className="h-4 w-4" /> },
  { label: "Resume Reviews", to: "/coach/resume-reviews", icon: <FileText className="h-4 w-4" /> },
  { label: "Assignments", to: "/coach/assignments", icon: <ListChecks className="h-4 w-4" /> },
  { label: "Profile", to: "/coach/profile", icon: <UserCircle className="h-4 w-4" /> },
  { label: "Notifications", to: "/coach/notifications", icon: <Bell className="h-4 w-4" /> },
];

const ADMIN_NAV: NavItem[] = [
  { label: "Admin Dashboard", to: "/admin/dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
  { label: "Users", to: "/admin/users", icon: <Users className="h-4 w-4" /> },
  { label: "Coach Approvals", to: "/admin/coach-approvals", icon: <UserCheck className="h-4 w-4" /> },
  { label: "Question Bank", to: "/admin/questions", icon: <BookOpen className="h-4 w-4" /> },
  { label: "Assessments", to: "/admin/assessments", icon: <ClipboardCheck className="h-4 w-4" /> },
  { label: "Companies", to: "/admin/companies", icon: <Building2 className="h-4 w-4" /> },
  { label: "Job Roles", to: "/admin/roles", icon: <Briefcase className="h-4 w-4" /> },
  { label: "Resources", to: "/admin/resources", icon: <FileText className="h-4 w-4" /> },
  { label: "Coaching Sessions", to: "/admin/bookings", icon: <CalendarCheck className="h-4 w-4" /> },
  { label: "Reports & Analytics", to: "/admin/reports", icon: <BarChart3 className="h-4 w-4" /> },
  { label: "Audit Logs", to: "/admin/audit-logs", icon: <ShieldCheck className="h-4 w-4" /> },
  { label: "System Settings", to: "/admin/settings", icon: <Settings className="h-4 w-4" /> },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems =
    user?.role === "admin" ? ADMIN_NAV : user?.role === "coach" ? COACH_NAV : STUDENT_NAV;

  const notifRoute =
    user?.role === "coach"
      ? "/coach/notifications"
      : user?.role === "admin"
      ? "/admin/dashboard"
      : "/student/notifications";

  const { data: notifData } = useQuery({
    queryKey: ["notifications-count"],
    queryFn: async () => (await apiClient.get<{ unread_count: number }>("/notifications?limit=1")).data,
    enabled: Boolean(user),
    refetchInterval: 30000,
  });

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen bg-slate-50 dark:bg-slate-950">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col border-r border-slate-200 bg-navy-900 text-slate-100 transition-all duration-200 ${
          collapsed ? "w-16" : "w-64"
        }`}
      >
        <div className="flex h-16 items-center justify-between px-4 border-b border-slate-800">
          {!collapsed && (
            <Link to="/" className="flex items-center gap-2 font-bold text-white tracking-tight">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold">
                IP
              </span>
              <span>InterviewPrep</span>
            </Link>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label="Toggle sidebar"
            className="rounded-md p-1.5 text-slate-300 hover:bg-slate-800"
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
          </button>
        </div>

        <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-2 py-3 space-y-0.5">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              title={collapsed ? item.label : undefined}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-600 text-white"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`
              }
            >
              <span className="shrink-0">{item.icon}</span>
              {!collapsed && <span className="truncate">{item.label}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-3">
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-950/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 flex w-72 flex-col bg-navy-900 text-slate-100">
            <div className="flex h-16 items-center justify-between px-4 border-b border-slate-800">
              <span className="font-bold text-white">InterviewPrep</span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation"
                className="p-1.5 text-slate-300"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-1">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${
                      isActive ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-800"
                    }`
                  }
                >
                  {item.icon}
                  <span>{item.label}</span>
                </NavLink>
              ))}
            </nav>
            <div className="border-t border-slate-800 p-3">
              <button
                type="button"
                onClick={handleLogout}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-300 hover:bg-slate-800"
              >
                <LogOut className="h-4 w-4" />
                <span>Sign Out</span>
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
              {user?.role} Portal
            </span>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <Link
              to={notifRoute}
              aria-label="Notifications"
              className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Bell className="h-4 w-4" />
              {(notifData?.unread_count ?? 0) > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
                  {notifData?.unread_count}
                </span>
              )}
            </Link>

            <div className="hidden sm:flex items-center gap-2 border-l border-slate-200 pl-3 dark:border-slate-700">
              <div className="text-right">
                <p className="text-sm font-medium text-slate-900 dark:text-white leading-none">
                  {user?.full_name}
                </p>
                <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{user?.email}</p>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
