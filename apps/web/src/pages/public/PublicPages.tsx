import React, { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  Award,
  BookOpen,
  CalendarCheck,
  CheckCircle2,
  ClipboardCheck,
  Code2,
  ShieldCheck,
  Target,
  Users,
} from "lucide-react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { apiClient, getErrorMessage } from "../../api/client";
import { Button, Card } from "../../components/ui";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";
import { roleHomePath } from "../../routes/ProtectedRoute";
import type { UserSummary } from "../../types";

function PublicNavbar() {
  const { user } = useAuth();
  return (
    <header className="border-b border-slate-200 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90 sticky top-0 z-40">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
        <Link to="/" className="flex items-center gap-2 font-bold text-slate-900 dark:text-white">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-navy-700 text-xs font-bold text-white">
            IP
          </span>
          <span className="text-lg tracking-tight">InterviewPrep</span>
        </Link>
        <nav className="flex items-center gap-4 text-sm font-medium">
          <Link to="/about" className="text-slate-600 hover:text-indigo-600 dark:text-slate-300">
            About
          </Link>
          {user ? (
            <Link to={roleHomePath(user.role)}>
              <Button size="sm">Open Dashboard</Button>
            </Link>
          ) : (
            <>
              <Link to="/coach-apply" className="hidden sm:inline text-slate-600 hover:text-indigo-600 dark:text-slate-300">
                Become a Coach
              </Link>
              <Link to="/login" className="text-slate-700 hover:text-indigo-600 dark:text-slate-200">
                Sign In
              </Link>
              <Link to="/register">
                <Button size="sm">Get Started</Button>
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}

export function LandingPage() {
  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <PublicNavbar />
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:py-24">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 dark:border-indigo-900 dark:bg-indigo-950 dark:text-indigo-300">
            <ShieldCheck className="h-3.5 w-3.5" /> Deterministic Coaching & Placement Readiness
          </span>
          <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl dark:text-white">
            Structured Interview Preparation with Verified Human Coaching
          </h1>
          <p className="mt-4 text-lg text-slate-600 dark:text-slate-300">
            Master technical interviews, aptitude tests, coding & SQL exercises, and HR rounds through
            curated question banks, timed assessments, rule-based study planners, and 1-on-1 mentor
            evaluations.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/register">
              <Button>Create Student Account</Button>
            </Link>
            <Link to="/coach-apply">
              <Button variant="secondary">Apply as a Mentor</Button>
            </Link>
            <Link to="/about">
              <Button variant="ghost">Explore Architecture</Button>
            </Link>
          </div>
        </div>

        <div className="mt-16 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {[
            {
              icon: <BookOpen className="h-5 w-5" />,
              title: "Curated Question Banks",
              desc: "300+ validated Technical, Aptitude, HR, Coding, and SQL exercises with detailed explanations.",
            },
            {
              icon: <ClipboardCheck className="h-5 w-5" />,
              title: "Timed Assessment Engine",
              desc: "Server-timed tests with countdowns, review palettes, negative marking, and topic breakdowns.",
            },
            {
              icon: <Code2 className="h-5 w-5" />,
              title: "Coding & SQL Practice",
              desc: "Monaco code editor, isolated SQL sandbox evaluation, and manual coach code reviews.",
            },
            {
              icon: <CalendarCheck className="h-5 w-5" />,
              title: "Coach Booking & Rubrics",
              desc: "Schedule 1-on-1 mock interviews with real coaches and download weighted evaluation reports.",
            },
            {
              icon: <Target className="h-5 w-5" />,
              title: "Rule-Based Study Planner",
              desc: "Transparent recommendations and daily study schedules tailored to your accuracy gaps.",
            },
            {
              icon: <Award className="h-5 w-5" />,
              title: "Analytics & Exports",
              desc: "Track readiness indicators, streaks, achievements, and export PDF/CSV progress reports.",
            },
          ].map((f) => (
            <Card key={f.title} className="p-6">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                {f.icon}
              </div>
              <h3 className="mt-4 text-base font-semibold text-slate-900 dark:text-white">{f.title}</h3>
              <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{f.desc}</p>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}

export function AboutPage() {
  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <PublicNavbar />
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 space-y-6">
        <h1 className="text-3xl font-bold text-slate-900 dark:text-white">About InterviewPrep</h1>
        <Card className="p-6 space-y-4 text-sm leading-relaxed text-slate-700 dark:text-slate-300">
          <p>
            InterviewPrep is a deterministic, transparent campus placement and interview coaching
            platform built for students, mentors, and placement administrators.
          </p>
          <p>
            Every readiness indicator, study plan, and topic recommendation is calculated from your
            recorded practice attempts, timed assessment scores, SQL/coding submissions, and verified
            human coach evaluations — with zero black-box AI scoring.
          </p>
          <div className="grid gap-4 sm:grid-cols-3 pt-2">
            <div className="rounded-lg bg-slate-50 p-4 dark:bg-slate-800">
              <Users className="h-5 w-5 text-indigo-600 mb-2" />
              <p className="font-semibold text-slate-900 dark:text-white">3 Dedicated Portals</p>
              <p className="text-xs mt-1 text-slate-500">Role-based workspaces for Students, Coaches, and Admins.</p>
            </div>
            <div className="rounded-lg bg-slate-50 p-4 dark:bg-slate-800">
              <CheckCircle2 className="h-5 w-5 text-emerald-600 mb-2" />
              <p className="font-semibold text-slate-900 dark:text-white">Explainable Rules</p>
              <p className="text-xs mt-1 text-slate-500">Every recommendation states the exact accuracy or deadline rule applied.</p>
            </div>
            <div className="rounded-lg bg-slate-50 p-4 dark:bg-slate-800">
              <ShieldCheck className="h-5 w-5 text-navy-700 dark:text-indigo-400 mb-2" />
              <p className="font-semibold text-slate-900 dark:text-white">Secure by Design</p>
              <p className="text-xs mt-1 text-slate-500">Argon2id passwords, rotating refresh tokens, CSRF checks, and RBAC.</p>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

export function LoginPage() {
  const { user, setAuthenticatedUser } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof loginSchema>>({
    resolver: zodResolver(loginSchema),
  });

  if (user) {
    return <Navigate to={roleHomePath(user.role)} replace />;
  }

  const onSubmit = async (values: z.infer<typeof loginSchema>) => {
    setServerError(null);
    try {
      const res = await apiClient.post<{ user: UserSummary; access_token: string }>("/auth/login", values);
      setAuthenticatedUser(res.data.user, res.data.access_token);
      pushToast(`Welcome back, ${res.data.user.full_name}!`, "success");
      navigate(roleHomePath(res.data.user.role), { replace: true });
    } catch (err) {
      setServerError(getErrorMessage(err, "Sign in failed"));
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <PublicNavbar />
      <div className="mx-auto max-w-md px-4 py-14">
        <Card className="p-6 sm:p-8">
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Sign in to InterviewPrep</h1>
          <p className="mt-1 text-sm text-slate-500">Access your student, coach, or administrator portal.</p>

          {serverError && (
            <div role="alert" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-200">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
            <div>
              <label htmlFor="email" className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                Email Address
              </label>
              <input
                id="email"
                type="email"
                {...register("email")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                placeholder="you@example.com"
              />
              {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label htmlFor="password" className="block text-sm font-medium text-slate-700 dark:text-slate-300">
                  Password
                </label>
                <Link to="/forgot-password" className="text-xs text-indigo-600 hover:underline">
                  Forgot password?
                </Link>
              </div>
              <input
                id="password"
                type="password"
                {...register("password")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                placeholder="••••••••"
              />
              {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>}
            </div>

            <Button type="submit" disabled={isSubmitting} className="w-full">
              {isSubmitting ? "Signing in..." : "Sign In"}
            </Button>
          </form>

          <div className="mt-6 border-t border-slate-200 pt-4 text-center text-xs text-slate-500 dark:border-slate-800">
            New student?{" "}
            <Link to="/register" className="font-medium text-indigo-600 hover:underline">
              Create an account
            </Link>{" "}
            · Mentor?{" "}
            <Link to="/coach-apply" className="font-medium text-indigo-600 hover:underline">
              Apply as Coach
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}

const registerSchema = z.object({
  full_name: z.string().min(2, "Full name must be at least 2 characters"),
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  college_name: z.string().optional(),
  degree: z.string().optional(),
  graduation_year: z.coerce.number().min(2000).max(2035).optional().or(z.literal("")),
});

export function RegisterPage() {
  const { setAuthenticatedUser } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof registerSchema>>({
    resolver: zodResolver(registerSchema),
  });

  const onSubmit = async (values: z.infer<typeof registerSchema>) => {
    setServerError(null);
    try {
      const payload = {
        full_name: values.full_name,
        email: values.email,
        password: values.password,
        college_name: values.college_name || null,
        degree: values.degree || null,
        graduation_year: values.graduation_year ? Number(values.graduation_year) : null,
      };
      const res = await apiClient.post<{ user: UserSummary; access_token: string }>("/auth/register", payload);
      setAuthenticatedUser(res.data.user, res.data.access_token);
      pushToast("Student account created! Welcome to InterviewPrep.", "success");
      navigate("/student/dashboard", { replace: true });
    } catch (err) {
      setServerError(getErrorMessage(err, "Registration failed"));
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <PublicNavbar />
      <div className="mx-auto max-w-lg px-4 py-12">
        <Card className="p-6 sm:p-8">
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Student Registration</h1>
          <p className="mt-1 text-sm text-slate-500">Start practising technical, aptitude, and HR interviews.</p>

          {serverError && (
            <div role="alert" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
            <div>
              <label className="block text-sm font-medium">Full Name</label>
              <input
                {...register("full_name")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
              {errors.full_name && <p className="mt-1 text-xs text-rose-600">{errors.full_name.message}</p>}
            </div>
            <div>
              <label className="block text-sm font-medium">Email</label>
              <input
                type="email"
                {...register("email")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
              {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
            </div>
            <div>
              <label className="block text-sm font-medium">Password (min 8 characters)</label>
              <input
                type="password"
                {...register("password")}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
              {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>}
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-medium">College / University</label>
                <input
                  {...register("college_name")}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-sm font-medium">Graduation Year</label>
                <input
                  type="number"
                  {...register("graduation_year")}
                  placeholder="2027"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium">Degree / Major</label>
              <input
                {...register("degree")}
                placeholder="B.Tech Computer Science"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>

            <Button type="submit" disabled={isSubmitting} className="w-full">
              {isSubmitting ? "Creating Account..." : "Register as Student"}
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}

const coachApplySchema = z.object({
  full_name: z.string().min(2),
  email: z.string().email(),
  password: z.string().min(8),
  designation: z.string().min(2),
  organization: z.string().optional(),
  years_of_experience: z.coerce.number().min(0).max(60),
  expertise_areas_text: z.string().min(2, "List at least one area of expertise"),
  qualifications: z.string().min(5),
  motivation: z.string().min(10),
  linkedin_or_portfolio: z.string().optional(),
});

export function CoachApplyPage() {
  const { pushToast } = useToast();
  const [submitted, setSubmitted] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof coachApplySchema>>({
    resolver: zodResolver(coachApplySchema),
  });

  const onSubmit = async (values: z.infer<typeof coachApplySchema>) => {
    setServerError(null);
    try {
      const expertise_areas = values.expertise_areas_text
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      await apiClient.post("/auth/coach-apply", {
        full_name: values.full_name,
        email: values.email,
        password: values.password,
        designation: values.designation,
        organization: values.organization || null,
        years_of_experience: values.years_of_experience,
        expertise_areas,
        qualifications: values.qualifications,
        motivation: values.motivation,
        linkedin_or_portfolio: values.linkedin_or_portfolio || null,
      });
      setSubmitted(true);
      pushToast("Coach application submitted for administrator approval.", "success");
    } catch (err) {
      setServerError(getErrorMessage(err));
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <PublicNavbar />
      <div className="mx-auto max-w-xl px-4 py-12">
        <Card className="p-6 sm:p-8">
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Apply as an Interview Coach</h1>
          <p className="mt-1 text-sm text-slate-500">
            Coach accounts require administrator verification before accepting student bookings.
          </p>

          {submitted ? (
            <div className="mt-6 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
              <p className="font-semibold">Application Received</p>
              <p className="mt-1">
                An administrator will review your qualifications. Once approved, you can sign in to configure your availability.
              </p>
              <Link to="/login" className="mt-3 inline-block font-medium text-indigo-700 underline">
                Return to Sign In
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
              {serverError && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
                  {serverError}
                </div>
              )}
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium">Full Name</label>
                  <input {...register("full_name")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                  {errors.full_name && <p className="mt-1 text-xs text-rose-600">{errors.full_name.message}</p>}
                </div>
                <div>
                  <label className="block text-sm font-medium">Email</label>
                  <input type="email" {...register("email")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                  {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>}
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium">Password</label>
                  <input type="password" {...register("password")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                  {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>}
                </div>
                <div>
                  <label className="block text-sm font-medium">Years of Experience</label>
                  <input type="number" {...register("years_of_experience")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium">Designation</label>
                  <input {...register("designation")} placeholder="Senior Backend Engineer" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                </div>
                <div>
                  <label className="block text-sm font-medium">Organization</label>
                  <input {...register("organization")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                </div>
              </div>
              <div>
                <label className="block text-sm font-medium">Expertise Areas (comma-separated)</label>
                <input {...register("expertise_areas_text")} placeholder="DSA, System Design, Python, HR Interviews" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                {errors.expertise_areas_text && <p className="mt-1 text-xs text-rose-600">{errors.expertise_areas_text.message}</p>}
              </div>
              <div>
                <label className="block text-sm font-medium">Qualifications</label>
                <textarea rows={2} {...register("qualifications")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                {errors.qualifications && <p className="mt-1 text-xs text-rose-600">{errors.qualifications.message}</p>}
              </div>
              <div>
                <label className="block text-sm font-medium">Mentoring Motivation</label>
                <textarea rows={3} {...register("motivation")} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                {errors.motivation && <p className="mt-1 text-xs text-rose-600">{errors.motivation.message}</p>}
              </div>
              <Button type="submit" disabled={isSubmitting} className="w-full">
                {isSubmitting ? "Submitting Application..." : "Submit Coach Application"}
              </Button>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await apiClient.post("/auth/forgot-password", { email });
      setSent(true);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <PublicNavbar />
      <div className="mx-auto max-w-md px-4 py-14">
        <Card className="p-6">
          <h1 className="text-xl font-bold">Reset Password</h1>
          <p className="mt-1 text-sm text-slate-500">Enter your registered email to receive a password reset link.</p>
          {sent ? (
            <div className="mt-4 rounded-lg bg-indigo-50 p-4 text-sm text-indigo-900">
              If an active account exists for <strong>{email}</strong>, reset instructions have been issued (check local Mailpit if SMTP is enabled).
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
              <Button type="submit" disabled={loading} className="w-full">
                {loading ? "Sending..." : "Send Reset Link"}
              </Button>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const tokenParam = searchParams.get("token") || "";
  const [token, setToken] = useState(tokenParam);
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await apiClient.post("/auth/reset-password", { token, new_password: password });
      setDone(true);
    } catch (error) {
      setErr(getErrorMessage(error));
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
      <PublicNavbar />
      <div className="mx-auto max-w-md px-4 py-14">
        <Card className="p-6">
          <h1 className="text-xl font-bold">Set New Password</h1>
          {done ? (
            <div className="mt-4 space-y-3 text-sm">
              <p className="text-emerald-700">Your password has been updated.</p>
              <Link to="/login">
                <Button className="w-full">Proceed to Login</Button>
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-4 space-y-4">
              {err && <p className="text-sm text-rose-600">{err}</p>}
              <div>
                <label className="block text-sm font-medium">Reset Token</label>
                <input
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-sm font-medium">New Password (min 8 chars)</label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <Button type="submit" className="w-full">
                Update Password
              </Button>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}
