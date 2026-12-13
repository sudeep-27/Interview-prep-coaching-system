import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart3, CheckCircle2, ClipboardCheck, Download, ShieldCheck, Upload, UserCheck, Users } from "lucide-react";
import { apiClient, getErrorMessage } from "../../api/client";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  SkeletonBlock,
  StatCard,
} from "../../components/ui";
import { useToast } from "../../hooks/useToast";
import type { CategoryItem, PaginatedResult, QuestionItem } from "../../types";

export function AdminDashboardPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["admin-dashboard"],
    queryFn: async () =>
      (
        await apiClient.get<{
          kpis: {
            total_students: number;
            active_students: number;
            total_coaches: number;
            pending_coach_approvals: number;
            published_questions: number;
            total_assessments: number;
            assessment_attempts: number;
            average_assessment_percentage: number | null;
            coaching_completion_rate: number | null;
            open_question_reports: number;
          };
          most_practised_subjects: { topic: string; attempts: number }[];
          common_weak_topics: { topic: string; accuracy: number; attempts: number }[];
          recent_activities: { id: number; actor: string; action: string; entity_type: string; created_at: string }[];
        }>("/admin/dashboard")
      ).data,
  });

  if (isLoading || !data) return <SkeletonBlock className="h-80" />;
  const { kpis } = data;

  return (
    <div className="space-y-6">
      <PageHeader title="Administrator Dashboard" subtitle="System-wide operational metrics and content health." />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Students (Active/Total)" value={`${kpis.active_students} / ${kpis.total_students}`} icon={<Users className="h-5 w-5" />} />
        <StatCard label="Coaches / Pending" value={`${kpis.total_coaches} / ${kpis.pending_coach_approvals}`} icon={<UserCheck className="h-5 w-5" />} />
        <StatCard
          label="Questions / Assessments"
          value={`${kpis.published_questions} / ${kpis.total_assessments}`}
          subtext={`${kpis.assessment_attempts} attempt(s) · Avg ${kpis.average_assessment_percentage ?? "-"}%`}
          icon={<ClipboardCheck className="h-5 w-5" />}
        />
        <StatCard
          label="Coaching Completion"
          value={kpis.coaching_completion_rate !== null ? `${kpis.coaching_completion_rate}%` : "-"}
          subtext={`${kpis.open_question_reports} open question report(s)`}
          icon={<BarChart3 className="h-5 w-5" />}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-3">Most Practised Subjects</h2>
          {data.most_practised_subjects.length === 0 ? (
            <p className="text-sm text-slate-500">No practice activity recorded yet.</p>
          ) : (
            <div className="space-y-2 text-sm">
              {data.most_practised_subjects.map((s) => (
                <div key={s.topic} className="flex justify-between">
                  <span>{s.topic}</span>
                  <Badge tone="indigo">{s.attempts} attempts</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-base font-semibold mb-3">Common Weak Topics</h2>
          {data.common_weak_topics.length === 0 ? (
            <p className="text-sm text-slate-500">Insufficient data to flag weak topics yet.</p>
          ) : (
            <div className="space-y-2 text-sm">
              {data.common_weak_topics.map((w) => (
                <div key={w.topic} className="flex justify-between">
                  <span>{w.topic}</span>
                  <Badge tone="danger">{w.accuracy}%</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="text-base font-semibold mb-3">Recent System Audit Activity</h2>
          <div className="space-y-2 text-xs">
            {data.recent_activities.map((a) => (
              <div key={a.id} className="border-b border-slate-100 pb-2 last:border-0 dark:border-slate-800">
                <p className="font-semibold">{a.action}</p>
                <p className="text-slate-500">
                  {a.actor} · {a.entity_type} · {new Date(a.created_at).toLocaleString()}
                </p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

export function AdminUsersPage() {
  const { pushToast } = useToast();
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["admin-users", search, role, page],
    queryFn: async () => {
      const p = new URLSearchParams({ page: String(page), page_size: "20" });
      if (search.trim()) p.set("search", search.trim());
      if (role) p.set("role", role);
      return (
        await apiClient.get<
          PaginatedResult<{
            id: number;
            full_name: string;
            email: string;
            role: string;
            status: string;
            xp_points: number;
            is_seed_data: boolean;
          }>
        >(`/admin/users?${p.toString()}`)
      ).data;
    },
  });

  const changeStatus = async (userId: number, status: string) => {
    try {
      await apiClient.patch(`/admin/users/${userId}/status`, { status });
      pushToast(`User status updated to ${status}.`, "success");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="User Management" subtitle="Search, filter, activate, suspend, or deactivate accounts." />
      <Card className="p-4 flex flex-wrap gap-3">
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by name or email..." className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
        <select value={role} onChange={(e) => setRole(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
          <option value="">All Roles</option>
          <option value="student">Students</option>
          <option value="coach">Coaches</option>
          <option value="admin">Administrators</option>
        </select>
      </Card>

      {isLoading ? (
        <SkeletonBlock />
      ) : (
        <Card className="p-4 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs text-slate-500 dark:border-slate-800">
                <th className="py-2">Name</th>
                <th className="py-2">Email</th>
                <th className="py-2">Role</th>
                <th className="py-2">Status</th>
                <th className="py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data?.items.map((u) => (
                <tr key={u.id} className="border-b border-slate-100 last:border-0 dark:border-slate-800">
                  <td className="py-2.5 font-medium">
                    {u.full_name} {u.is_seed_data && <Badge>Seed</Badge>}
                  </td>
                  <td className="py-2.5 text-xs">{u.email}</td>
                  <td className="py-2.5"><Badge tone="indigo">{u.role}</Badge></td>
                  <td className="py-2.5">
                    <Badge tone={u.status === "active" ? "success" : "danger"}>{u.status}</Badge>
                  </td>
                  <td className="py-2.5 text-right space-x-2">
                    {u.status !== "active" && (
                      <Button size="sm" variant="secondary" onClick={() => changeStatus(u.id, "active")}>Activate</Button>
                    )}
                    {u.status === "active" && u.role !== "admin" && (
                      <Button size="sm" variant="danger" onClick={() => changeStatus(u.id, "suspended")}>Suspend</Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

export function AdminCoachApprovalsPage() {
  const { pushToast } = useToast();
  const [notes, setNotes] = useState<Record<number, string>>({});
  const { data, isLoading, refetch } = useQuery({
    queryKey: ["admin-coach-apps"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            id: number;
            full_name: string;
            email: string;
            designation: string;
            years_of_experience: number;
            expertise_areas: string[];
            qualifications: string;
            motivation: string;
            status: string;
          }[];
        }>("/admin/coach-applications")
      ).data,
  });

  const decide = async (appId: number, decision: "approved" | "rejected") => {
    try {
      await apiClient.post(`/admin/coach-applications/${appId}/review`, {
        decision,
        review_notes: notes[appId] || `Marked ${decision} by admin.`,
      });
      pushToast(`Coach application ${decision}.`, "success");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Coach Applications" subtitle="Verify coach credentials before granting mentoring access." />
      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No coach applications" description="Prospective mentor applications appear here." />
      ) : (
        <div className="space-y-4">
          {data.items.map((app) => (
            <Card key={app.id} className="p-5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-bold">{app.full_name} ({app.email})</h3>
                  <p className="text-xs text-slate-500">{app.designation} · {app.years_of_experience} yr(s) experience</p>
                </div>
                <Badge tone={app.status === "approved" ? "success" : app.status === "rejected" ? "danger" : "warning"}>
                  {app.status}
                </Badge>
              </div>
              <p className="text-xs"><strong>Qualifications:</strong> {app.qualifications}</p>
              <p className="text-xs"><strong>Motivation:</strong> {app.motivation}</p>
              {app.status === "pending" && (
                <div className="flex flex-wrap gap-2 pt-2">
                  <input
                    value={notes[app.id] || ""}
                    onChange={(e) => setNotes((p) => ({ ...p, [app.id]: e.target.value }))}
                    placeholder="Optional review notes..."
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                  />
                  <Button size="sm" onClick={() => decide(app.id, "approved")}>Approve</Button>
                  <Button size="sm" variant="danger" onClick={() => decide(app.id, "rejected")}>Reject</Button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function AdminQuestionsPage() {
  const { pushToast } = useToast();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [topicId, setTopicId] = useState("");
  const [difficulty, setDifficulty] = useState("medium");
  const [optA, setOptA] = useState("");
  const [optB, setOptB] = useState("");
  const [optC, setOptC] = useState("");
  const [optD, setOptD] = useState("");
  const [correctKey, setCorrectKey] = useState("A");
  const [explanation, setExplanation] = useState("");
  const [importFile, setImportFile] = useState<File | null>(null);

  const { data: catData } = useQuery({
    queryKey: ["categories"],
    queryFn: async () => (await apiClient.get<{ items: CategoryItem[] }>("/questions/categories")).data,
  });

  const { data: qData, refetch } = useQuery({
    queryKey: ["admin-questions"],
    queryFn: async () => (await apiClient.get<PaginatedResult<QuestionItem>>("/questions?page_size=25")).data,
  });

  const { data: reports, refetch: refetchReports } = useQuery({
    queryKey: ["admin-q-reports"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; question_title: string; reason: string; details: string; status: string }[] }>("/admin/question-reports")).data,
  });

  const selectedCat = catData?.items.find((c) => String(c.id) === categoryId);

  const createQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.post("/questions", {
        title,
        description,
        category_id: Number(categoryId),
        topic_id: Number(topicId),
        question_type: "mcq",
        difficulty,
        explanation,
        options: [
          { option_key: "A", option_text: optA, is_correct: correctKey === "A", option_order: 0 },
          { option_key: "B", option_text: optB, is_correct: correctKey === "B", option_order: 1 },
          { option_key: "C", option_text: optC, is_correct: correctKey === "C", option_order: 2 },
          { option_key: "D", option_text: optD, is_correct: correctKey === "D", option_order: 3 },
        ],
        status: "published",
      });
      pushToast("Question created and published.", "success");
      setTitle("");
      setDescription("");
      setExplanation("");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const handleBulkImport = async () => {
    if (!importFile) return;
    const form = new FormData();
    form.append("file", importFile);
    try {
      const res = await apiClient.post<{ message: string }>("/questions/import", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      pushToast(res.data.message, "success");
      setImportFile(null);
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const toggleStatus = async (q: QuestionItem) => {
    const next = q.status === "published" ? "archived" : "published";
    await apiClient.patch(`/questions/${q.id}/status?new_status=${next}`);
    await refetch();
  };

  const resolveReport = async (id: number) => {
    await apiClient.post(`/admin/question-reports/${id}/resolve`, {
      status: "resolved",
      resolution_notes: "Reviewed by admin.",
    });
    await refetchReports();
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Question Bank Management" subtitle="Create, import (CSV/JSON), publish, archive, and moderate reported questions." />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-6 lg:col-span-2">
          <h2 className="text-base font-semibold mb-3">Create New MCQ Question</h2>
          <form onSubmit={createQuestion} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <select required value={categoryId} onChange={(e) => { setCategoryId(e.target.value); setTopicId(""); }} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                <option value="">Category...</option>
                {catData?.items.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
              <select required value={topicId} onChange={(e) => setTopicId(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                <option value="">Topic...</option>
                {selectedCat?.topics.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
              <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Question title..." className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            <textarea required rows={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Question prompt..." className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            <div className="grid gap-2 sm:grid-cols-2">
              <input required value={optA} onChange={(e) => setOptA(e.target.value)} placeholder="Option A" className="rounded border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800" />
              <input required value={optB} onChange={(e) => setOptB(e.target.value)} placeholder="Option B" className="rounded border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800" />
              <input required value={optC} onChange={(e) => setOptC(e.target.value)} placeholder="Option C" className="rounded border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800" />
              <input required value={optD} onChange={(e) => setOptD(e.target.value)} placeholder="Option D" className="rounded border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <select value={correctKey} onChange={(e) => setCorrectKey(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                {["A", "B", "C", "D"].map((k) => <option key={k} value={k}>Correct: {k}</option>)}
              </select>
              <input required value={explanation} onChange={(e) => setExplanation(e.target.value)} placeholder="Detailed explanation..." className="sm:col-span-2 rounded border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <Button type="submit">Publish Question</Button>
          </form>
        </Card>

        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold">Bulk Import & Reports</h2>
          <div className="space-y-2 border-b border-slate-200 pb-4 dark:border-slate-800">
            <input type="file" accept=".csv,.json" onChange={(e) => setImportFile(e.target.files?.[0] || null)} className="text-xs w-full" />
            <Button size="sm" variant="secondary" disabled={!importFile} onClick={handleBulkImport}>
              <Upload className="h-3.5 w-3.5" /> Import CSV/JSON
            </Button>
          </div>
          <div className="space-y-2">
            <p className="text-xs font-semibold uppercase text-slate-500">Reported Questions</p>
            {reports?.items.filter((r) => r.status === "open").map((r) => (
              <div key={r.id} className="rounded border border-slate-200 p-2.5 text-xs space-y-1 dark:border-slate-800">
                <p className="font-semibold">{r.question_title}</p>
                <p className="text-slate-500">{r.reason}: {r.details}</p>
                <Button size="sm" onClick={() => resolveReport(r.id)}>Resolve</Button>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-3">Recent Questions ({qData?.total || 0})</h2>
        <div className="space-y-2">
          {qData?.items.map((q) => (
            <div key={q.id} className="flex items-center justify-between rounded border border-slate-200 p-3 text-sm dark:border-slate-800">
              <div>
                <p className="font-medium">{q.title}</p>
                <p className="text-xs text-slate-500">{q.topic_name} · {q.difficulty} · {q.question_type}</p>
              </div>
              <Button size="sm" variant="secondary" onClick={() => toggleStatus(q)}>
                {q.status === "published" ? "Archive" : "Publish"}
              </Button>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

export function AdminAssessmentsPage() {
  const { pushToast } = useToast();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [type, setType] = useState("technical");
  const [duration, setDuration] = useState(20);
  const [passing, setPassing] = useState(2);
  const [negRatio, setNegRatio] = useState(0);
  const [selectedQIds, setSelectedQIds] = useState<number[]>([]);

  const { data: qData } = useQuery({
    queryKey: ["admin-assmt-qs"],
    queryFn: async () => (await apiClient.get<PaginatedResult<QuestionItem>>("/questions?page_size=50")).data,
  });

  const { data: assmts, refetch } = useQuery({
    queryKey: ["admin-assessments"],
    queryFn: async () =>
      (await apiClient.get<PaginatedResult<{ id: number; title: string; assessment_type: string; duration_minutes: number; question_count: number; status: string }>>("/assessments?page_size=50")).data,
  });

  const toggleQ = (id: number) => {
    setSelectedQIds((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  };

  const createAssessment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedQIds.length === 0) {
      pushToast("Select at least one question.", "error");
      return;
    }
    try {
      await apiClient.post("/assessments", {
        title,
        description,
        assessment_type: type,
        duration_minutes: duration,
        passing_marks: passing,
        negative_marking_ratio: negRatio,
        status: "published",
        questions: selectedQIds.map((qid, i) => ({ question_id: qid, marks: 1, question_order: i + 1 })),
      });
      pushToast("Assessment published!", "success");
      setTitle("");
      setDescription("");
      setSelectedQIds([]);
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const toggleStatus = async (id: number, current: string) => {
    const next = current === "published" ? "archived" : "published";
    await apiClient.patch(`/assessments/${id}/status?new_status=${next}`);
    await refetch();
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Assessment Template Management" subtitle="Create, configure negative marking, and publish timed assessments." />

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold">Create Assessment Template</h2>
        <form onSubmit={createAssessment} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-4">
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Assessment Title" className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            <select value={type} onChange={(e) => setType(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
              <option value="technical">Technical</option>
              <option value="aptitude">Aptitude</option>
              <option value="hr">HR Knowledge</option>
              <option value="company">Company Test</option>
              <option value="full_length">Full Length</option>
              <option value="custom">Custom</option>
            </select>
            <input type="number" min={5} value={duration} onChange={(e) => setDuration(Number(e.target.value))} placeholder="Duration (min)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <input required value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Assessment description..." className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            <div className="grid grid-cols-2 gap-2">
              <input type="number" min={0} step="0.5" value={passing} onChange={(e) => setPassing(Number(e.target.value))} placeholder="Pass marks" className="rounded-lg border border-slate-300 px-2 py-2 text-xs dark:border-slate-700 dark:bg-slate-800" />
              <input type="number" min={0} max={1} step="0.25" value={negRatio} onChange={(e) => setNegRatio(Number(e.target.value))} placeholder="Neg ratio" className="rounded-lg border border-slate-300 px-2 py-2 text-xs dark:border-slate-700 dark:bg-slate-800" />
            </div>
          </div>
          <div className="max-h-40 overflow-y-auto rounded-lg border border-slate-200 p-3 space-y-1.5 dark:border-slate-800">
            <p className="text-xs font-semibold text-slate-500">Select Questions ({selectedQIds.length} selected)</p>
            {qData?.items.filter((q) => !["coding", "sql"].includes(q.question_type)).map((q) => (
              <label key={q.id} className="flex items-center gap-2 text-xs">
                <input type="checkbox" checked={selectedQIds.includes(q.id)} onChange={() => toggleQ(q.id)} />
                <span>{q.title} ({q.topic_name})</span>
              </label>
            ))}
          </div>
          <Button type="submit">Publish Assessment</Button>
        </form>
      </Card>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-3">Published & Draft Assessments</h2>
        <div className="space-y-2">
          {assmts?.items.map((a) => (
            <div key={a.id} className="flex items-center justify-between rounded border border-slate-200 p-3 text-sm dark:border-slate-800">
              <div>
                <p className="font-medium">{a.title}</p>
                <p className="text-xs text-slate-500">{a.assessment_type} · {a.question_count} Qs · {a.duration_minutes}m</p>
              </div>
              <Button size="sm" variant="secondary" onClick={() => toggleStatus(a.id, a.status)}>
                {a.status === "published" ? "Archive" : "Publish"}
              </Button>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

export function AdminCompaniesPage() {
  const { pushToast } = useToast();
  const [name, setName] = useState("");
  const [industry, setIndustry] = useState("Technology");
  const [overview, setOverview] = useState("");
  const { data, refetch } = useQuery({
    queryKey: ["admin-companies"],
    queryFn: async () => (await apiClient.get<{ items: { id: number; name: string; industry: string; is_active: boolean }[] }>("/companies?include_inactive=true")).data,
  });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.post("/companies", { name, industry, overview, available_roles: ["Software Engineer"] });
      setName("");
      setOverview("");
      pushToast("Company profile created.", "success");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Company Profile Management" subtitle="Add and maintain company recruitment preparation profiles." />
      <Card className="p-6">
        <form onSubmit={create} className="grid gap-3 sm:grid-cols-4 items-end">
          <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Company Name" className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <input required value={industry} onChange={(e) => setIndustry(e.target.value)} placeholder="Industry" className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <input required value={overview} onChange={(e) => setOverview(e.target.value)} placeholder="Overview..." className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <Button type="submit">Add Company</Button>
        </form>
      </Card>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data?.items.map((c) => (
          <Card key={c.id} className="p-4 flex justify-between items-center">
            <div>
              <p className="font-semibold">{c.name}</p>
              <p className="text-xs text-slate-500">{c.industry}</p>
            </div>
            <Badge tone={c.is_active ? "success" : "neutral"}>{c.is_active ? "Active" : "Inactive"}</Badge>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function AdminJobRolesPage() {
  const { pushToast } = useToast();
  const [title, setTitle] = useState("");
  const [overview, setOverview] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const { data, refetch } = useQuery({
    queryKey: ["admin-roles"],
    queryFn: async () => (await apiClient.get<{ items: { id: number; title: string; required_skills: string[] }[] }>("/job-roles?include_inactive=true")).data,
  });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.post("/job-roles", {
        title,
        overview,
        required_skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
      });
      setTitle("");
      setOverview("");
      setSkillsText("");
      pushToast("Job role track added.", "success");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Job-Role Track Management" subtitle="Configure preparation tracks and required skill mappings." />
      <Card className="p-6">
        <form onSubmit={create} className="grid gap-3 sm:grid-cols-4 items-end">
          <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Role Title" className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <input required value={skillsText} onChange={(e) => setSkillsText(e.target.value)} placeholder="Skills (comma separated)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <input required value={overview} onChange={(e) => setOverview(e.target.value)} placeholder="Overview..." className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <Button type="submit">Add Job Role</Button>
        </form>
      </Card>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data?.items.map((r) => (
          <Card key={r.id} className="p-4">
            <p className="font-semibold">{r.title}</p>
            <div className="mt-2 flex flex-wrap gap-1">
              {r.required_skills.slice(0, 4).map((s) => <Badge key={s} tone="indigo">{s}</Badge>)}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function AdminResourcesPage() {
  const { pushToast } = useToast();
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [markdown, setMarkdown] = useState("");
  const { data, refetch } = useQuery({
    queryKey: ["admin-resources"],
    queryFn: async () => (await apiClient.get<PaginatedResult<{ id: number; title: string; resource_type: string; status: string }>>("/resources?page_size=40")).data,
  });

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.post("/resources", {
        title,
        summary,
        content_markdown: markdown,
        resource_type: "technical_note",
        difficulty: "beginner",
      });
      setTitle("");
      setSummary("");
      setMarkdown("");
      pushToast("Learning resource published.", "success");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Learning Resource Management" subtitle="Publish technical guides, cheat sheets, and aptitude reference notes." />
      <Card className="p-6">
        <form onSubmit={create} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Resource Title" className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            <input required value={summary} onChange={(e) => setSummary(e.target.value)} placeholder="Short summary..." className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <textarea required rows={3} value={markdown} onChange={(e) => setMarkdown(e.target.value)} placeholder="Content..." className="w-full rounded-lg border border-slate-300 p-3 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <Button type="submit">Publish Resource</Button>
        </form>
      </Card>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data?.items.map((r) => (
          <Card key={r.id} className="p-4 flex justify-between items-center">
            <div>
              <p className="font-semibold text-sm">{r.title}</p>
              <p className="text-xs text-slate-500">{r.resource_type}</p>
            </div>
            <Badge tone="success">{r.status}</Badge>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function AdminBookingsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["admin-all-bookings"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; student_name: string; coach_name: string; topic_focus: string; status: string; scheduled_start: string }[] }>("/bookings")).data,
  });

  return (
    <div className="space-y-6">
      <PageHeader title="Coaching Session Monitoring" subtitle="Platform-wide oversight of all coaching appointments." />
      {isLoading ? (
        <SkeletonBlock />
      ) : (
        <Card className="p-4 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs text-slate-500 dark:border-slate-800">
                <th className="py-2">Student</th>
                <th className="py-2">Coach</th>
                <th className="py-2">Topic</th>
                <th className="py-2">Scheduled</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {data?.items.map((b) => (
                <tr key={b.id} className="border-b border-slate-100 last:border-0 dark:border-slate-800">
                  <td className="py-2">{b.student_name}</td>
                  <td className="py-2">{b.coach_name}</td>
                  <td className="py-2">{b.topic_focus}</td>
                  <td className="py-2 text-xs">{new Date(b.scheduled_start).toLocaleString()}</td>
                  <td className="py-2"><Badge tone="indigo">{b.status}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

export function AdminReportsPage() {
  const exports = [
    { label: "Export User Report (CSV)", href: "/api/v1/reports/admin/users.csv" },
    { label: "Export Assessment Statistics (CSV)", href: "/api/v1/reports/admin/assessments.csv" },
    { label: "Export Coaching Sessions (CSV)", href: "/api/v1/reports/admin/coaching-sessions.csv" },
    { label: "Export Question Bank (CSV)", href: "/api/v1/reports/admin/questions.csv" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader title="Administrative Reports & Exports" subtitle="Download real-time CSV exports generated directly from MySQL records." />
      <div className="grid gap-4 sm:grid-cols-2">
        {exports.map((ex) => (
          <Card key={ex.href} className="p-5 flex items-center justify-between">
            <span className="font-semibold text-sm">{ex.label}</span>
            <a href={ex.href} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white">
              <Download className="h-3.5 w-3.5" /> Download
            </a>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function AdminAuditLogsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["admin-audit-logs"],
    queryFn: async () =>
      (await apiClient.get<PaginatedResult<{ id: number; actor_email: string; action: string; entity_type: string; entity_id?: string; ip_address?: string; created_at: string }>>("/admin/audit-logs?page_size=50")).data,
  });

  return (
    <div className="space-y-6">
      <PageHeader title="Security & Administrative Audit Logs" subtitle="Immutable trail of authentication, moderation, and administrative actions." />
      {isLoading ? (
        <SkeletonBlock />
      ) : (
        <Card className="p-4 overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-left text-slate-500 dark:border-slate-800">
                <th className="py-2">Timestamp</th>
                <th className="py-2">Actor</th>
                <th className="py-2">Action</th>
                <th className="py-2">Entity</th>
                <th className="py-2">IP</th>
              </tr>
            </thead>
            <tbody>
              {data?.items.map((l) => (
                <tr key={l.id} className="border-b border-slate-100 last:border-0 dark:border-slate-800">
                  <td className="py-2">{new Date(l.created_at).toLocaleString()}</td>
                  <td className="py-2">{l.actor_email}</td>
                  <td className="py-2 font-semibold">{l.action}</td>
                  <td className="py-2">{l.entity_type} #{l.entity_id || "-"}</td>
                  <td className="py-2">{l.ip_address || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

export function AdminSettingsPage() {
  const { pushToast } = useToast();
  const [lowAcc, setLowAcc] = useState(50);
  const [medAcc, setMedAcc] = useState(75);
  const [upcomingDays, setUpcomingDays] = useState(14);

  const { data } = useQuery({
    queryKey: ["admin-settings"],
    queryFn: async () =>
      (await apiClient.get<{ items: { setting_key: string; setting_value: Record<string, number>; description: string }[] }>("/admin/settings")).data,
  });

  const saveRuleSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.put("/admin/settings/recommendation_rules", {
        setting_value: {
          low_accuracy_threshold: lowAcc,
          medium_accuracy_threshold: medAcc,
          min_attempts_for_advancement: 5,
          repeated_wrong_threshold: 2,
          upcoming_interview_days: upcomingDays,
        },
        description: "Deterministic recommendation rule thresholds",
      });
      pushToast("Recommendation thresholds updated.", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6 max-w-2xl">
      <PageHeader title="System Settings" subtitle="Configure deterministic recommendation rules and platform thresholds." />
      <Card className="p-6">
        <h2 className="text-base font-semibold mb-4">Recommendation Engine Thresholds</h2>
        <form onSubmit={saveRuleSettings} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium">Low Accuracy (&lt;%)</label>
              <input type="number" min={10} max={70} value={lowAcc} onChange={(e) => setLowAcc(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-xs font-medium">Medium Accuracy (≤%)</label>
              <input type="number" min={50} max={95} value={medAcc} onChange={(e) => setMedAcc(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-xs font-medium">Interview Sprint (days)</label>
              <input type="number" min={3} max={60} value={upcomingDays} onChange={(e) => setUpcomingDays(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
          </div>
          <Button type="submit">Save Thresholds</Button>
        </form>
      </Card>
      {data && (
        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-2">Persisted Configuration Records</h3>
          <pre className="text-xs overflow-auto rounded bg-slate-50 p-3 dark:bg-slate-800">
            {JSON.stringify(data.items, null, 2)}
          </pre>
        </Card>
      )}
    </div>
  );
}
