import React from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Award,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Download,
  Flame,
  Target,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiClient } from "../../api/client";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  SkeletonBlock,
  StatCard,
} from "../../components/ui";

interface DashboardPayload {
  readiness: {
    overall_score: number | null;
    measured_components: number;
    total_components: number;
    components: {
      key: string;
      label: string;
      weight: number;
      score: number | null;
      status: string;
    }[];
    methodology_note: string;
  };
  kpis: {
    total_questions_attempted: number;
    correct_percentage: number | null;
    completed_assessments: number;
    upcoming_coaching_sessions: number;
    completed_mock_interviews: number;
    study_streak: number;
    xp_points: number;
    pending_assignments: number;
    goals_completed: number;
    goals_total: number;
  };
  target_interview_date: string | null;
  upcoming_sessions: {
    id: number;
    coach_name: string;
    topic_focus: string;
    status: string;
    scheduled_start: string;
  }[];
  goals: {
    id: number;
    title: string;
    target_value: number;
    current_value: number;
    is_completed: boolean;
  }[];
  topic_performance: { topic: string; attempts: number; correct: number; accuracy: number }[];
  weak_topics: { topic: string; attempts: number; accuracy: number }[];
  weekly_progress: { date: string; attempts: number }[];
  assessment_trend: { assessment: string; percentage: number; date: string }[];
  recent_activities: {
    id: number;
    activity_type: string;
    description: string;
    xp_awarded: number;
    created_at: string;
  }[];
  recommendations: {
    priority: string;
    rule_code: string;
    title: string;
    action_label: string;
    action_url: string;
    reason: string;
  }[];
}

export function StudentDashboardPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["student-dashboard"],
    queryFn: async () => (await apiClient.get<DashboardPayload>("/analytics/student/dashboard")).data,
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <SkeletonBlock className="h-16" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <SkeletonBlock />
          <SkeletonBlock />
          <SkeletonBlock />
          <SkeletonBlock />
        </div>
        <SkeletonBlock className="h-72" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <EmptyState
        title="Unable to load dashboard"
        description="Could not fetch your latest preparation metrics from the server."
      />
    );
  }

  const { readiness, kpis } = data;
  const isNewStudent = kpis.total_questions_attempted === 0 && kpis.completed_assessments === 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Student Dashboard"
        subtitle="Real-time overview of your placement readiness, assessments, and coaching schedule."
        actions={
          <>
            <Link to="/student/practice">
              <Button>Start Practice</Button>
            </Link>
            <a
              href="/api/v1/reports/student/progress.pdf"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <Download className="h-4 w-4" /> Export Progress PDF
            </a>
          </>
        }
      />

      {isNewStudent && (
        <Card className="border-indigo-200 bg-indigo-50/70 p-5 dark:border-indigo-900 dark:bg-indigo-950/30">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-base font-semibold text-indigo-950 dark:text-indigo-200">
                Welcome! Set your preparation baseline
              </h2>
              <p className="mt-1 text-sm text-indigo-800 dark:text-indigo-300">
                Complete your profile target role/company and attempt 5 starter questions to unlock
                personalized topic analytics and readiness tracking.
              </p>
            </div>
            <div className="flex gap-2">
              <Link to="/student/profile">
                <Button size="sm" variant="secondary">
                  Complete Profile
                </Button>
              </Link>
              <Link to="/student/practice">
                <Button size="sm">Attempt Starter Quiz</Button>
              </Link>
            </div>
          </div>
        </Card>
      )}

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Readiness Indicator"
          value={readiness.overall_score !== null ? `${readiness.overall_score}%` : "Insufficient Data"}
          subtext={`${readiness.measured_components}/${readiness.total_components} pillars measured`}
          icon={<Target className="h-5 w-5" />}
        />
        <StatCard
          label="Questions Attempted"
          value={kpis.total_questions_attempted}
          subtext={
            kpis.correct_percentage !== null
              ? `${kpis.correct_percentage}% accuracy`
              : "No graded attempts yet"
          }
          icon={<CheckCircle2 className="h-5 w-5" />}
        />
        <StatCard
          label="Assessments & Mocks"
          value={`${kpis.completed_assessments} / ${kpis.completed_mock_interviews}`}
          subtext="Assessments / Mock interviews"
          icon={<ClipboardCheck className="h-5 w-5" />}
        />
        <StatCard
          label="Study Streak & XP"
          value={`${kpis.study_streak}d · ${kpis.xp_points} XP`}
          subtext={`${kpis.upcoming_coaching_sessions} upcoming coaching session(s)`}
          icon={<Flame className="h-5 w-5" />}
        />
      </div>

      {/* Readiness Breakdown & Recommendations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Readiness Pillar Breakdown
            </h2>
            <Badge tone="indigo">Weighted Formula</Badge>
          </div>
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">{readiness.methodology_note}</p>
          <div className="mt-4 space-y-3">
            {readiness.components.map((c) => (
              <div key={c.key} className="space-y-1">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium text-slate-700 dark:text-slate-300">
                    {c.label} <span className="text-xs text-slate-400">({c.weight}%)</span>
                  </span>
                  <span className="font-semibold text-slate-900 dark:text-white">
                    {c.score !== null ? `${c.score}%` : "Insufficient data"}
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-100 dark:bg-slate-800">
                  <div
                    className="h-2 rounded-full bg-indigo-600 transition-all"
                    style={{ width: `${c.score !== null ? Math.min(100, c.score) : 0}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              Rule-Based Preparation Recommendations
            </h2>
            <Badge tone="neutral">Deterministic</Badge>
          </div>
          {data.recommendations.length === 0 ? (
            <p className="text-sm text-slate-500">No recommendations generated yet.</p>
          ) : (
            <div className="space-y-3">
              {data.recommendations.map((rec, idx) => (
                <div
                  key={`${rec.rule_code}-${idx}`}
                  className="rounded-lg border border-slate-200 p-3 dark:border-slate-800"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <Badge
                          tone={
                            rec.priority === "high"
                              ? "danger"
                              : rec.priority === "medium"
                              ? "warning"
                              : "success"
                          }
                        >
                          {rec.priority}
                        </Badge>
                        <span className="text-sm font-semibold text-slate-900 dark:text-white">
                          {rec.title}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">{rec.reason}</p>
                    </div>
                    <Link to={rec.action_url} className="shrink-0">
                      <Button size="sm" variant="secondary">
                        {rec.action_label}
                      </Button>
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">7-Day Practice Activity</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.weekly_progress}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="attempts" fill="#4f46e5" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h2 className="text-base font-semibold mb-4">Assessment Score Trend</h2>
          {data.assessment_trend.length === 0 ? (
            <EmptyState
              title="No completed assessments yet"
              description="Take a timed assessment to chart your score progression."
              action={
                <Link to="/student/assessments">
                  <Button size="sm">Browse Assessments</Button>
                </Link>
              }
            />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.assessment_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="assessment" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="percentage" stroke="#1e3a8a" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      {/* Bottom Grid: Upcoming Sessions, Weak Topics, Goals, Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Calendar className="h-4 w-4 text-indigo-600" /> Upcoming Coaching
            </h2>
            <Link to="/student/coaching" className="text-xs text-indigo-600 hover:underline">
              View all
            </Link>
          </div>
          {data.upcoming_sessions.length === 0 ? (
            <p className="text-sm text-slate-500">
              No upcoming sessions.{" "}
              <Link to="/student/coaches" className="text-indigo-600 underline">
                Book a coach
              </Link>
              .
            </p>
          ) : (
            <div className="space-y-2.5">
              {data.upcoming_sessions.map((s) => (
                <div key={s.id} className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-800/70">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{s.topic_focus}</span>
                    <Badge tone="indigo">{s.status}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    with {s.coach_name} · {new Date(s.scheduled_start).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>
          )}
          {data.target_interview_date && (
            <p className="mt-4 text-xs text-slate-500">
              Target Interview Date: <strong>{new Date(data.target_interview_date).toLocaleDateString()}</strong>
            </p>
          )}
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-600" /> Weak Subject Areas
            </h2>
            <Link to="/student/analytics" className="text-xs text-indigo-600 hover:underline">
              Analytics
            </Link>
          </div>
          {data.weak_topics.length === 0 ? (
            <p className="text-sm text-slate-500">
              No weak topics flagged below 60% accuracy yet. Keep practising across subjects.
            </p>
          ) : (
            <div className="space-y-2.5">
              {data.weak_topics.map((wt) => (
                <div key={wt.topic} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 text-sm dark:border-slate-800">
                  <div>
                    <p className="font-medium">{wt.topic}</p>
                    <p className="text-xs text-slate-500">{wt.attempts} attempts</p>
                  </div>
                  <Badge tone="danger">{wt.accuracy}%</Badge>
                </div>
              ))}
            </div>
          )}

          <div className="mt-5 pt-4 border-t border-slate-200 dark:border-slate-800">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-semibold">Goals ({kpis.goals_completed}/{kpis.goals_total})</span>
              <span className="text-xs text-slate-500">{kpis.pending_assignments} coach task(s)</span>
            </div>
            {data.goals.map((g) => (
              <div key={g.id} className="text-xs flex justify-between py-1">
                <span className="truncate">{g.title}</span>
                <span className="font-medium">
                  {g.current_value}/{g.target_value}
                </span>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Activity className="h-4 w-4 text-emerald-600" /> Recent Activity
            </h2>
            <Link to="/student/achievements" className="text-xs text-indigo-600 hover:underline">
              Badges
            </Link>
          </div>
          {data.recent_activities.length === 0 ? (
            <p className="text-sm text-slate-500">No recorded activity yet.</p>
          ) : (
            <div className="space-y-2.5">
              {data.recent_activities.map((act) => (
                <div key={act.id} className="flex items-start justify-between gap-2 text-xs border-b border-slate-100 pb-2 last:border-0 dark:border-slate-800">
                  <div>
                    <p className="font-medium text-slate-800 dark:text-slate-200">{act.description}</p>
                    <p className="text-slate-400">{new Date(act.created_at).toLocaleString()}</p>
                  </div>
                  <Badge tone="success">+{act.xp_awarded} XP</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
