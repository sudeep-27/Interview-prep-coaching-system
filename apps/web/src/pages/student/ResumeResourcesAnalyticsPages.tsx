import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Award, Bell, Bookmark, CheckCircle2, Download, FileText, Trash2, Upload } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiClient, getErrorMessage } from "../../api/client";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  SkeletonBlock,
} from "../../components/ui";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";
import type { CategoryItem, PaginatedResult } from "../../types";

interface ResumeItem {
  id: number;
  version_label: string;
  target_role?: string | null;
  original_filename: string;
  file_size_bytes: number;
  is_primary: boolean;
  checklist_status: Record<string, boolean>;
  checklist_completion_pct: number;
  created_at: string;
  reviews: {
    id: number;
    coach_name: string;
    status: string;
    section_feedback: Record<string, string>;
    overall_comments?: string | null;
    completed_at?: string | null;
  }[];
}

export function ResumeManagementPage() {
  const { pushToast } = useToast();
  const [versionLabel, setVersionLabel] = useState("SDE Resume v1");
  const [targetRole, setTargetRole] = useState("Software Engineer");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [coachId, setCoachId] = useState("");
  const [reviewNotes, setReviewNotes] = useState("");

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["resumes"],
    queryFn: async () => (await apiClient.get<{ items: ResumeItem[] }>("/resumes")).data,
  });

  const { data: coaches } = useQuery({
    queryKey: ["coaches-for-resume"],
    queryFn: async () =>
      (await apiClient.get<{ items: { user_id: number; full_name: string; designation: string }[] }>("/coaches")).data,
  });

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      pushToast("Please select a PDF or DOCX file.", "error");
      return;
    }
    setUploading(true);
    try {
      const form = new FormData();
      form.append("version_label", versionLabel);
      form.append("target_role", targetRole);
      form.append("is_primary", "true");
      form.append("file", file);
      await apiClient.post("/resumes", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      pushToast("Resume uploaded securely.", "success");
      setFile(null);
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    } finally {
      setUploading(false);
    }
  };

  const toggleChecklist = async (resume: ResumeItem, key: string) => {
    try {
      await apiClient.patch(`/resumes/${resume.id}/checklist`, {
        checklist_status: { [key]: !resume.checklist_status[key] },
      });
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const requestReview = async (resumeId: number) => {
    try {
      await apiClient.post(`/resumes/${resumeId}/request-review`, {
        coach_id: coachId ? Number(coachId) : null,
        student_notes: reviewNotes || null,
      });
      pushToast("Resume review requested from coach.", "success");
      setReviewNotes("");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const deleteResume = async (resumeId: number) => {
    try {
      await apiClient.delete(`/resumes/${resumeId}`);
      pushToast("Resume deleted.", "info");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Resume Management & Coach Review"
        subtitle="Upload PDF or DOCX versions, run the rule-based resume audit checklist, and request coach feedback."
      />

      <Card className="p-6">
        <h2 className="text-base font-semibold mb-4">Upload Resume (PDF / DOCX, max 5 MB)</h2>
        <form onSubmit={handleUpload} className="grid gap-4 sm:grid-cols-4 items-end">
          <div>
            <label className="block text-xs font-medium">Version Label</label>
            <input
              required
              value={versionLabel}
              onChange={(e) => setVersionLabel(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-xs font-medium">Target Role</label>
            <input
              value={targetRole}
              onChange={(e) => setTargetRole(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-xs font-medium">File (.pdf or .docx)</label>
            <input
              type="file"
              accept=".pdf,.docx"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="mt-1 w-full text-xs"
            />
          </div>
          <Button type="submit" disabled={uploading}>
            <Upload className="h-4 w-4" /> {uploading ? "Uploading..." : "Upload Resume"}
          </Button>
        </form>
      </Card>

      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState icon={<FileText className="h-5 w-5" />} title="No resumes uploaded" description="Upload your resume to begin self-checking and requesting mentor reviews." />
      ) : (
        <div className="space-y-4">
          {data.items.map((r) => (
            <Card key={r.id} className="p-6 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold">{r.version_label}</h3>
                    {r.is_primary && <Badge tone="indigo">Primary</Badge>}
                    <Badge tone="success">Checklist: {r.checklist_completion_pct}%</Badge>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {r.original_filename} · {(r.file_size_bytes / 1024).toFixed(1)} KB · Target: {r.target_role || "General"}
                  </p>
                </div>
                <div className="flex gap-2">
                  <a
                    href={`/api/v1/resumes/${r.id}/download`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700"
                  >
                    <Download className="h-3.5 w-3.5" /> Download
                  </a>
                  <Button size="sm" variant="danger" onClick={() => deleteResume(r.id)}>
                    <Trash2 className="h-3.5 w-3.5" /> Delete
                  </Button>
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase text-slate-500 mb-2">Resume Audit Checklist</p>
                <div className="grid gap-2 sm:grid-cols-3 text-xs">
                  {Object.entries(r.checklist_status).map(([key, val]) => (
                    <label key={key} className="flex items-center gap-2 rounded border border-slate-200 p-2 dark:border-slate-800">
                      <input type="checkbox" checked={val} onChange={() => toggleChecklist(r, key)} />
                      <span className="capitalize">{key.replace(/_/g, " ")}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="border-t border-slate-200 pt-4 dark:border-slate-800 space-y-3">
                <div className="flex flex-wrap gap-2 items-center">
                  <select
                    value={coachId}
                    onChange={(e) => setCoachId(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="">Any Available Coach</option>
                    {coaches?.items.map((c) => (
                      <option key={c.user_id} value={c.user_id}>
                        {c.full_name} ({c.designation})
                      </option>
                    ))}
                  </select>
                  <input
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                    placeholder="Notes for coach (e.g. targeting backend roles)..."
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                  />
                  <Button size="sm" onClick={() => requestReview(r.id)}>
                    Request Coach Review
                  </Button>
                </div>

                {r.reviews.map((rev) => (
                  <div key={rev.id} className="rounded-lg bg-slate-50 p-3 text-xs space-y-1.5 dark:bg-slate-800">
                    <div className="flex justify-between font-semibold">
                      <span>Review by {rev.coach_name}</span>
                      <Badge tone={rev.status === "completed" ? "success" : "indigo"}>{rev.status}</Badge>
                    </div>
                    {rev.overall_comments && <p>{rev.overall_comments}</p>}
                    {Object.entries(rev.section_feedback || {}).map(([sec, fb]) => (
                      <p key={sec}>
                        <strong className="capitalize">{sec.replace(/_/g, " ")}:</strong> {fb}
                      </p>
                    ))}
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function ResourceLibraryPage() {
  const { pushToast } = useToast();
  const [search, setSearch] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [activeId, setActiveId] = useState<number | null>(null);

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["resources", search, resourceType, difficulty],
    queryFn: async () => {
      const p = new URLSearchParams({ page_size: "40" });
      if (search.trim()) p.set("search", search.trim());
      if (resourceType) p.set("resource_type", resourceType);
      if (difficulty) p.set("difficulty", difficulty);
      return (
        await apiClient.get<
          PaginatedResult<{
            id: number;
            title: string;
            resource_type: string;
            difficulty: string;
            topic_name?: string;
            summary: string;
            estimated_read_minutes: number;
            is_bookmarked: boolean;
            is_completed: boolean;
            has_pdf: boolean;
          }>
        >(`/resources?${p.toString()}`)
      ).data;
    },
  });

  const { data: detail } = useQuery({
    queryKey: ["resource-detail", activeId],
    queryFn: async () =>
      (
        await apiClient.get<{
          id: number;
          title: string;
          summary: string;
          content_markdown?: string | null;
          external_url?: string | null;
          has_pdf: boolean;
          is_completed: boolean;
          is_bookmarked: boolean;
        }>(`/resources/${activeId}`)
      ).data,
    enabled: Boolean(activeId),
  });

  const toggleProgress = async (id: number, patch: { is_bookmarked?: boolean; is_completed?: boolean }) => {
    try {
      const p = new URLSearchParams();
      if (patch.is_bookmarked !== undefined) p.set("is_bookmarked", String(patch.is_bookmarked));
      if (patch.is_completed !== undefined) p.set("is_completed", String(patch.is_completed));
      await apiClient.post(`/resources/${id}/progress?${p.toString()}`);
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Learning Resource Library"
        subtitle="Technical notes, aptitude formulas, SQL references, cheat sheets, and HR STAR guides."
      />

      <Card className="p-4 grid gap-3 sm:grid-cols-3">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search notes & guides..."
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
        />
        <select
          value={resourceType}
          onChange={(e) => setResourceType(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Resource Types</option>
          <option value="technical_note">Technical Notes</option>
          <option value="aptitude_formula">Aptitude Formulas</option>
          <option value="cheat_sheet">Cheat Sheets</option>
          <option value="sql_reference">SQL Reference</option>
          <option value="hr_guide">HR & STAR Guides</option>
          <option value="interview_guide">Interview Guides</option>
        </select>
        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Levels</option>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </select>
      </Card>

      {isLoading ? (
        <SkeletonBlock />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-3 lg:col-span-1 max-h-[70vh] overflow-y-auto">
            {data?.items.map((r) => (
              <Card
                key={r.id}
                className={`p-4 cursor-pointer transition-colors ${
                  activeId === r.id ? "border-indigo-600 ring-1 ring-indigo-600" : ""
                }`}
              >
                <div onClick={() => setActiveId(r.id)}>
                  <div className="flex items-center justify-between gap-2">
                    <Badge tone="indigo">{r.resource_type.replace(/_/g, " ")}</Badge>
                    <Badge tone={r.is_completed ? "success" : "neutral"}>
                      {r.is_completed ? "Completed" : `${r.estimated_read_minutes}m`}
                    </Badge>
                  </div>
                  <h3 className="mt-2 text-sm font-semibold">{r.title}</h3>
                  <p className="mt-1 text-xs text-slate-500 line-clamp-2">{r.summary}</p>
                </div>
                <div className="mt-2 flex gap-2">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => toggleProgress(r.id, { is_bookmarked: !r.is_bookmarked })}
                  >
                    <Bookmark className={`h-3.5 w-3.5 ${r.is_bookmarked ? "fill-indigo-600 text-indigo-600" : ""}`} />
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => toggleProgress(r.id, { is_completed: !r.is_completed })}
                  >
                    <CheckCircle2 className={`h-3.5 w-3.5 ${r.is_completed ? "text-emerald-600" : ""}`} />
                  </Button>
                </div>
              </Card>
            ))}
          </div>

          <Card className="p-6 lg:col-span-2">
            {!detail ? (
              <EmptyState title="Select a learning resource" description="Click any study guide on the left to read its content." />
            ) : (
              <div className="space-y-4">
                <h2 className="text-xl font-bold">{detail.title}</h2>
                <p className="text-sm text-slate-600 dark:text-slate-300">{detail.summary}</p>
                {detail.content_markdown && (
                  <pre className="whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm font-sans leading-relaxed dark:bg-slate-800">
                    {detail.content_markdown}
                  </pre>
                )}
                <div className="flex flex-wrap gap-3">
                  {detail.has_pdf && (
                    <a
                      href={`/api/v1/resources/${detail.id}/download`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white"
                    >
                      <Download className="h-4 w-4" /> Download PDF
                    </a>
                  )}
                  {detail.external_url && (
                    <a
                      href={detail.external_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium dark:border-slate-700"
                    >
                      Open External Reference
                    </a>
                  )}
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}

export function PerformanceAnalyticsPage() {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [categoryId, setCategoryId] = useState("");

  const { data: catData } = useQuery({
    queryKey: ["categories"],
    queryFn: async () => (await apiClient.get<{ items: CategoryItem[] }>("/questions/categories")).data,
  });

  const { data, isLoading } = useQuery({
    queryKey: ["student-analytics", startDate, endDate, categoryId],
    queryFn: async () => {
      const p = new URLSearchParams();
      if (startDate) p.set("start_date", startDate);
      if (endDate) p.set("end_date", endDate);
      if (categoryId) p.set("category_id", categoryId);
      return (
        await apiClient.get<{
          readiness: { overall_score: number | null; methodology_note: string };
          summary: {
            total_attempts: number;
            overall_accuracy: number | null;
            average_response_time_seconds: number | null;
            coding_submissions: number;
            coding_success_rate: number | null;
            completed_study_minutes: number;
            task_completion_percentage: number | null;
          };
          topic_accuracy: { topic: string; accuracy: number; attempts: number }[];
          difficulty_performance: { difficulty: string; accuracy: number; attempts: number }[];
          improvement_trend: { date: string; accuracy: number; attempts: number }[];
          weak_topics: { topic: string; accuracy: number }[];
          strong_topics: { topic: string; accuracy: number }[];
        }>(`/analytics/student/performance?${p.toString()}`)
      ).data;
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Performance Analytics"
        subtitle="Real metrics derived from your practice attempts, assessments, coding submissions, and study logs."
      />

      <Card className="p-4 grid gap-3 sm:grid-cols-3">
        <div>
          <label className="block text-xs font-medium">From Date</label>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
        </div>
        <div>
          <label className="block text-xs font-medium">To Date</label>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
        </div>
        <div>
          <label className="block text-xs font-medium">Subject Category</label>
          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">All Categories</option>
            {catData?.items.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
      </Card>

      {isLoading || !data ? (
        <SkeletonBlock className="h-80" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-5">
              <p className="text-xs text-slate-500">Overall Accuracy</p>
              <p className="mt-1 text-2xl font-bold">
                {data.summary.overall_accuracy !== null ? `${data.summary.overall_accuracy}%` : "Insufficient data"}
              </p>
              <p className="text-xs text-slate-400">{data.summary.total_attempts} total attempt(s)</p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-slate-500">Avg Response Time</p>
              <p className="mt-1 text-2xl font-bold">
                {data.summary.average_response_time_seconds !== null ? `${data.summary.average_response_time_seconds}s` : "-"}
              </p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-slate-500">Coding Success Rate</p>
              <p className="mt-1 text-2xl font-bold">
                {data.summary.coding_success_rate !== null ? `${data.summary.coding_success_rate}%` : "No submissions"}
              </p>
              <p className="text-xs text-slate-400">{data.summary.coding_submissions} submission(s)</p>
            </Card>
            <Card className="p-5">
              <p className="text-xs text-slate-500">Study Planner Execution</p>
              <p className="mt-1 text-2xl font-bold">{data.summary.completed_study_minutes} min</p>
              <p className="text-xs text-slate-400">
                {data.summary.task_completion_percentage !== null
                  ? `${data.summary.task_completion_percentage}% tasks completed`
                  : "No tasks yet"}
              </p>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-5">
              <h2 className="text-base font-semibold mb-4">Topic Proficiency Radar</h2>
              {data.topic_accuracy.length < 3 ? (
                <p className="text-sm text-slate-500">Attempt questions across at least 3 topics to render the radar chart.</p>
              ) : (
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <RadarChart data={data.topic_accuracy.slice(0, 8)}>
                      <PolarGrid />
                      <PolarAngleAxis dataKey="topic" tick={{ fontSize: 10 }} />
                      <Radar dataKey="accuracy" stroke="#4f46e5" fill="#4f46e5" fillOpacity={0.35} />
                      <Tooltip />
                    </RadarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>

            <Card className="p-5">
              <h2 className="text-base font-semibold mb-4">Difficulty-Wise Accuracy</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.difficulty_performance}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="difficulty" />
                    <YAxis domain={[0, 100]} />
                    <Tooltip />
                    <Bar dataKey="accuracy" fill="#1e3a8a" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <Card className="p-5">
            <h2 className="text-base font-semibold mb-4">Accuracy Improvement Over Time</h2>
            {data.improvement_trend.length === 0 ? (
              <p className="text-sm text-slate-500">No dated graded attempts in the selected range.</p>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.improvement_trend}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} />
                    <Tooltip />
                    <Line type="monotone" dataKey="accuracy" stroke="#10b981" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}

export function AchievementsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["achievements"],
    queryFn: async () =>
      (
        await apiClient.get<{
          xp_points: number;
          current_streak: number;
          longest_streak: number;
          leaderboard_opt_in: boolean;
          personal_records: {
            longest_streak_days: number;
            best_assessment_percentage: number | null;
            total_correct_answers: number;
          };
          achievements: {
            id: number;
            name: string;
            description: string;
            xp_reward: number;
            unlocked: boolean;
            unlocked_at?: string | null;
          }[];
          leaderboard: {
            rank: number;
            user_id: number;
            full_name: string;
            xp_points: number;
            current_streak: number;
            is_current_user: boolean;
          }[];
        }>("/notifications/achievements/me")
      ).data,
  });

  if (isLoading || !data) return <SkeletonBlock className="h-64" />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Achievements & Milestones"
        subtitle="Earn XP and badges strictly from verified preparation activities."
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <Card className="p-5">
          <p className="text-xs text-slate-500">Total Experience Points</p>
          <p className="mt-1 text-2xl font-bold text-indigo-600">{data.xp_points} XP</p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500">Current / Best Streak</p>
          <p className="mt-1 text-2xl font-bold">
            {data.current_streak}d / {data.longest_streak}d
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500">Best Assessment Score</p>
          <p className="mt-1 text-2xl font-bold">
            {data.personal_records.best_assessment_percentage !== null
              ? `${data.personal_records.best_assessment_percentage}%`
              : "-"}
          </p>
        </Card>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {data.achievements.map((a) => (
          <Card key={a.id} className={`p-5 ${a.unlocked ? "border-emerald-300 dark:border-emerald-800" : "opacity-65"}`}>
            <div className="flex items-center justify-between">
              <Award className={`h-6 w-6 ${a.unlocked ? "text-amber-500" : "text-slate-400"}`} />
              <Badge tone={a.unlocked ? "success" : "neutral"}>
                {a.unlocked ? "Unlocked" : `+${a.xp_reward} XP`}
              </Badge>
            </div>
            <h3 className="mt-3 font-semibold">{a.name}</h3>
            <p className="mt-1 text-xs text-slate-500">{a.description}</p>
          </Card>
        ))}
      </div>

      <Card className="p-6">
        <h2 className="text-base font-semibold mb-3">Leaderboard (Opt-In Students)</h2>
        {!data.leaderboard_opt_in ? (
          <p className="text-sm text-slate-500">
            You have opted out of the public leaderboard in your Account Settings.
          </p>
        ) : (
          <div className="space-y-2">
            {data.leaderboard.map((row) => (
              <div
                key={row.user_id}
                className={`flex items-center justify-between rounded-lg p-3 text-sm ${
                  row.is_current_user ? "bg-indigo-50 font-semibold dark:bg-indigo-950/40" : "bg-slate-50 dark:bg-slate-800"
                }`}
              >
                <span>
                  #{row.rank} · {row.full_name} {row.is_current_user && "(You)"}
                </span>
                <span>{row.xp_points} XP · {row.current_streak}d streak</span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

export function NotificationsPage() {
  const qc = useQueryClient();
  const { data, isLoading, refetch } = useQuery({
    queryKey: ["notifications-list"],
    queryFn: async () =>
      (
        await apiClient.get<{
          unread_count: number;
          items: { id: number; category: string; title: string; message: string; is_read: boolean; created_at: string }[];
        }>("/notifications")
      ).data,
  });

  const markRead = async (id: number) => {
    await apiClient.post(`/notifications/${id}/read`);
    await refetch();
    qc.invalidateQueries({ queryKey: ["notifications-count"] });
  };

  const markAll = async () => {
    await apiClient.post("/notifications/read-all");
    await refetch();
    qc.invalidateQueries({ queryKey: ["notifications-count"] });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Notifications"
        subtitle="Session confirmations, reminders, feedback alerts, and study milestones."
        actions={
          <Button size="sm" variant="secondary" onClick={markAll}>
            Mark All Read
          </Button>
        }
      />
      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState icon={<Bell className="h-5 w-5" />} title="All caught up" description="No notifications yet." />
      ) : (
        <div className="space-y-2.5">
          {data.items.map((n) => (
            <Card key={n.id} className={`p-4 flex items-start justify-between gap-4 ${!n.is_read ? "border-indigo-300 bg-indigo-50/30 dark:bg-indigo-950/20" : ""}`}>
              <div>
                <div className="flex items-center gap-2">
                  <Badge tone="indigo">{n.category}</Badge>
                  <span className="font-semibold text-sm">{n.title}</span>
                </div>
                <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{n.message}</p>
                <p className="mt-1 text-xs text-slate-400">{new Date(n.created_at).toLocaleString()}</p>
              </div>
              {!n.is_read && (
                <Button size="sm" variant="secondary" onClick={() => markRead(n.id)}>
                  Mark Read
                </Button>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function StudentProfilePage() {
  const { pushToast } = useToast();
  const { refreshUser } = useAuth();
  const { data: profile, isLoading } = useQuery({
    queryKey: ["student-profile"],
    queryFn: async () =>
      (
        await apiClient.get<{
          full_name: string;
          college_name?: string;
          degree?: string;
          graduation_year?: number;
          experience_level: string;
          target_job_role_id?: number;
          target_company_id?: number;
          daily_study_minutes: number;
          skills: string[];
          bio?: string;
        }>("/students/profile")
      ).data,
  });

  const { data: roles } = useQuery({
    queryKey: ["job-roles-select"],
    queryFn: async () => (await apiClient.get<{ items: { id: number; title: string }[] }>("/job-roles")).data,
  });

  const { data: companies } = useQuery({
    queryKey: ["companies-select"],
    queryFn: async () => (await apiClient.get<{ items: { id: number; name: string }[] }>("/companies")).data,
  });

  const [fullName, setFullName] = useState("");
  const [college, setCollege] = useState("");
  const [degree, setDegree] = useState("");
  const [roleId, setRoleId] = useState("");
  const [companyId, setCompanyId] = useState("");
  const [dailyMins, setDailyMins] = useState(60);
  const [skillsText, setSkillsText] = useState("");
  const [bio, setBio] = useState("");

  useEffect(() => {
    if (!profile) return;
    setFullName(profile.full_name || "");
    setCollege(profile.college_name || "");
    setDegree(profile.degree || "");
    setRoleId(profile.target_job_role_id ? String(profile.target_job_role_id) : "");
    setCompanyId(profile.target_company_id ? String(profile.target_company_id) : "");
    setDailyMins(profile.daily_study_minutes || 60);
    setSkillsText((profile.skills || []).join(", "));
    setBio(profile.bio || "");
  }, [profile]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.put("/students/profile", {
        full_name: fullName,
        college_name: college || null,
        degree: degree || null,
        target_job_role_id: roleId ? Number(roleId) : null,
        target_company_id: companyId ? Number(companyId) : null,
        daily_study_minutes: dailyMins,
        skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
        bio: bio || null,
      });
      await refreshUser();
      pushToast("Student profile saved.", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  if (isLoading) return <SkeletonBlock />;

  return (
    <div className="space-y-6">
      <PageHeader title="Student Profile & Targets" subtitle="Configure your target job role, company, and daily study capacity." />
      <Card className="p-6 max-w-2xl">
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="block text-sm font-medium">Full Name</label>
            <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium">College / University</label>
              <input value={college} onChange={(e) => setCollege(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-sm font-medium">Degree</label>
              <input value={degree} onChange={(e) => setDegree(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-sm font-medium">Target Job Role</label>
              <select value={roleId} onChange={(e) => setRoleId(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                <option value="">Select Role</option>
                {roles?.items.map((r) => (
                  <option key={r.id} value={r.id}>{r.title}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium">Target Company</label>
              <select value={companyId} onChange={(e) => setCompanyId(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                <option value="">Select Company</option>
                {companies?.items.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium">Daily Study Minutes</label>
            <input type="number" min={15} max={480} value={dailyMins} onChange={(e) => setDailyMins(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div>
            <label className="block text-sm font-medium">Skills (comma-separated)</label>
            <input value={skillsText} onChange={(e) => setSkillsText(e.target.value)} placeholder="Python, SQL, React, DSA" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div>
            <label className="block text-sm font-medium">Bio / Career Objective</label>
            <textarea rows={3} value={bio} onChange={(e) => setBio(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <Button type="submit">Save Profile</Button>
        </form>
      </Card>
    </div>
  );
}

export function StudentSettingsPage() {
  const { user, refreshUser } = useAuth();
  const { pushToast } = useToast();
  const [timezone, setTimezone] = useState(user?.timezone || "Asia/Kolkata");
  const [leaderboardOptIn, setLeaderboardOptIn] = useState(user?.leaderboard_opt_in ?? true);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const { data: sessions } = useQuery({
    queryKey: ["auth-sessions"],
    queryFn: async () =>
      (await apiClient.get<{ id: number; ip_address?: string; created_at: string; is_active: boolean }[]>("/auth/sessions")).data,
  });

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.patch("/users/me/settings", {
        timezone,
        leaderboard_opt_in: leaderboardOptIn,
      });
      await refreshUser();
      pushToast("Preferences updated.", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.post("/auth/change-password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      pushToast("Password updated successfully.", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6 max-w-2xl">
      <PageHeader title="Account Settings" subtitle="Manage timezone, privacy, password, and active sessions." />
      <Card className="p-6">
        <h2 className="text-base font-semibold mb-4">Preferences & Privacy</h2>
        <form onSubmit={saveSettings} className="space-y-4">
          <div>
            <label className="block text-sm font-medium">Display Timezone</label>
            <input value={timezone} onChange={(e) => setTimezone(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={leaderboardOptIn} onChange={(e) => setLeaderboardOptIn(e.target.checked)} />
            <span>Participate in the student XP leaderboard</span>
          </label>
          <Button type="submit">Save Preferences</Button>
        </form>
      </Card>

      <Card className="p-6">
        <h2 className="text-base font-semibold mb-4">Change Password</h2>
        <form onSubmit={changePassword} className="space-y-3">
          <input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} placeholder="Current Password" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <input type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="New Password (min 8 chars)" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <Button type="submit">Update Password</Button>
        </form>
      </Card>

      {sessions && (
        <Card className="p-6">
          <h2 className="text-base font-semibold mb-3">Recent Sessions</h2>
          <div className="space-y-2 text-xs">
            {sessions.slice(0, 5).map((s) => (
              <div key={s.id} className="flex justify-between rounded bg-slate-50 p-2.5 dark:bg-slate-800">
                <span>IP: {s.ip_address || "localhost"} · {new Date(s.created_at).toLocaleString()}</span>
                <Badge tone={s.is_active ? "success" : "neutral"}>{s.is_active ? "Active" : "Revoked"}</Badge>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
