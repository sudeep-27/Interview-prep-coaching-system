import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, Building2, Calendar, CheckCircle2, Download, Plus, Trash2 } from "lucide-react";
import { apiClient, getErrorMessage } from "../../api/client";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  SkeletonBlock,
} from "../../components/ui";
import { useToast } from "../../hooks/useToast";
import type { CategoryItem } from "../../types";

export function StudyPlannerPage() {
  const { pushToast } = useToast();
  const qc = useQueryClient();
  const [title, setTitle] = useState("Placement Sprint Plan");
  const [targetDate, setTargetDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 21);
    return d.toISOString().split("T")[0];
  });
  const [dailyMinutes, setDailyMinutes] = useState(60);
  const [selectedSubjects, setSelectedSubjects] = useState<string[]>([
    "Data Structures and Algorithms",
    "SQL",
    "Quantitative Aptitude",
  ]);
  const [activePlanId, setActivePlanId] = useState<number | null>(null);

  const [goalTitle, setGoalTitle] = useState("");
  const [goalTarget, setGoalTarget] = useState(20);
  const [submittingNotes, setSubmittingNotes] = useState<Record<number, string>>({});

  const { data: catData } = useQuery({
    queryKey: ["categories"],
    queryFn: async () => (await apiClient.get<{ items: CategoryItem[] }>("/questions/categories")).data,
  });

  const { data: plansData, refetch: refetchPlans } = useQuery({
    queryKey: ["study-plans"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            id: number;
            title: string;
            target_interview_date: string;
            daily_study_minutes: number;
            total_tasks: number;
            completed_tasks: number;
            generation_summary?: string;
          }[];
        }>("/planner/study-plans")
      ).data,
  });

  const selectedPlanId = activePlanId || plansData?.items[0]?.id || null;

  const { data: planDetail, refetch: refetchDetail } = useQuery({
    queryKey: ["study-plan-detail", selectedPlanId],
    queryFn: async () =>
      (
        await apiClient.get<{
          id: number;
          title: string;
          generation_summary?: string;
          tasks: {
            id: number;
            title: string;
            description: string;
            task_type: string;
            priority: string;
            scheduled_date: string;
            estimated_minutes: number;
            status: string;
          }[];
        }>(`/planner/study-plans/${selectedPlanId}`)
      ).data,
    enabled: Boolean(selectedPlanId),
  });

  const { data: goalsData, refetch: refetchGoals } = useQuery({
    queryKey: ["prep-goals"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            id: number;
            title: string;
            goal_type: string;
            target_value: number;
            current_value: number;
            end_date: string;
            is_completed: boolean;
          }[];
        }>("/planner/goals")
      ).data,
  });

  const { data: assignmentsData, refetch: refetchAssignments } = useQuery({
    queryKey: ["student-assignments"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            id: number;
            coach_name: string;
            title: string;
            description: string;
            due_date?: string | null;
            priority: string;
            status: string;
            submissions: { id: number; submission_notes: string; coach_review_notes?: string | null }[];
          }[];
        }>("/planner/assignments")
      ).data,
  });

  const allTopics = (catData?.items || []).flatMap((c) => c.topics);

  const toggleSubject = (name: string) => {
    setSelectedSubjects((prev) =>
      prev.includes(name) ? prev.filter((x) => x !== name) : [...prev, name]
    );
  };

  const generatePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedSubjects.length === 0) {
      pushToast("Select at least one subject.", "error");
      return;
    }
    try {
      const res = await apiClient.post<{ id: number }>("/planner/study-plans/generate", {
        title,
        target_interview_date: targetDate,
        daily_study_minutes: dailyMinutes,
        selected_subjects: selectedSubjects,
      });
      setActivePlanId(res.data.id);
      await refetchPlans();
      pushToast("Rule-based study plan generated!", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const toggleTaskDone = async (taskId: number, currentStatus: string) => {
    const nextStatus = currentStatus === "completed" ? "pending" : "completed";
    try {
      await apiClient.patch(`/planner/tasks/${taskId}`, { status: nextStatus });
      await refetchDetail();
      await refetchPlans();
      qc.invalidateQueries({ queryKey: ["student-dashboard"] });
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const rescheduleTask = async (taskId: number, newDate: string) => {
    try {
      await apiClient.patch(`/planner/tasks/${taskId}`, {
        status: "rescheduled",
        scheduled_date: newDate,
      });
      await refetchDetail();
      pushToast("Task rescheduled.", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const createGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    const today = new Date().toISOString().split("T")[0];
    const nextWeek = new Date(Date.now() + 7 * 86400000).toISOString().split("T")[0];
    try {
      await apiClient.post("/planner/goals", {
        title: goalTitle,
        goal_type: "weekly",
        metric_type: "questions",
        target_value: goalTarget,
        start_date: today,
        end_date: nextWeek,
      });
      setGoalTitle("");
      await refetchGoals();
      pushToast("Preparation goal added.", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const incrementGoal = async (g: { id: number; current_value: number }) => {
    await apiClient.patch(`/planner/goals/${g.id}`, { current_value: g.current_value + 1 });
    await refetchGoals();
  };

  const deleteGoal = async (id: number) => {
    await apiClient.delete(`/planner/goals/${id}`);
    await refetchGoals();
  };

  const submitAssignment = async (id: number) => {
    const notes = submittingNotes[id] || "";
    try {
      await apiClient.post(`/planner/assignments/${id}/submit`, { submission_notes: notes });
      pushToast("Assignment submitted for coach review.", "success");
      await refetchAssignments();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Personalised Study Planner"
        subtitle="Generate balanced rule-based schedules, track weekly goals, and complete coach assignments."
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-6 lg:col-span-2">
          <h2 className="text-base font-semibold mb-4">Generate Study Plan</h2>
          <form onSubmit={generatePlan} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium">Plan Title</label>
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs font-medium">Target Interview Date</label>
                <input
                  type="date"
                  required
                  value={targetDate}
                  onChange={(e) => setTargetDate(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs font-medium">Daily Study Minutes</label>
                <input
                  type="number"
                  min={20}
                  max={360}
                  value={dailyMinutes}
                  onChange={(e) => setDailyMinutes(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium mb-2">Subjects to Include</label>
              <div className="flex flex-wrap gap-2 max-h-36 overflow-y-auto">
                {allTopics.slice(0, 18).map((t) => {
                  const active = selectedSubjects.includes(t.name);
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => toggleSubject(t.name)}
                      className={`rounded-full px-3 py-1 text-xs font-medium border ${
                        active
                          ? "bg-indigo-600 text-white border-indigo-600"
                          : "bg-slate-50 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300"
                      }`}
                    >
                      {t.name}
                    </button>
                  );
                })}
              </div>
            </div>
            <Button type="submit">
              <Calendar className="h-4 w-4" /> Generate Schedule
            </Button>
          </form>
        </Card>

        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold">Preparation Goals</h2>
          <form onSubmit={createGoal} className="flex gap-2">
            <input
              required
              value={goalTitle}
              onChange={(e) => setGoalTitle(e.target.value)}
              placeholder="New weekly goal..."
              className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="number"
              min={1}
              max={200}
              value={goalTarget}
              onChange={(e) => setGoalTarget(Number(e.target.value))}
              className="w-16 rounded-lg border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <Button size="sm" type="submit">
              <Plus className="h-4 w-4" />
            </Button>
          </form>

          <div className="space-y-2.5">
            {goalsData?.items.map((g) => (
              <div key={g.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{g.title}</span>
                  <div className="flex items-center gap-1">
                    <Button size="sm" variant="secondary" onClick={() => incrementGoal(g)}>
                      +1
                    </Button>
                    <button type="button" onClick={() => deleteGoal(g.id)} className="text-slate-400 hover:text-rose-600 p-1">
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                <p className="mt-1 text-slate-500">
                  Progress: {g.current_value} / {g.target_value} {g.is_completed ? "· Completed ✓" : ""}
                </p>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {planDetail && (
        <Card className="p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">{planDetail.title}</h2>
              <p className="text-xs text-slate-500">{planDetail.generation_summary}</p>
            </div>
            <div className="flex items-center gap-2">
              {plansData && plansData.items.length > 1 && (
                <select
                  value={planDetail.id}
                  onChange={(e) => setActivePlanId(Number(e.target.value))}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                >
                  {plansData.items.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.title} ({p.completed_tasks}/{p.total_tasks})
                    </option>
                  ))}
                </select>
              )}
              <a
                href={`/api/v1/reports/student/study-plan/${planDetail.id}.csv`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700"
              >
                <Download className="h-3.5 w-3.5" /> Export CSV
              </a>
            </div>
          </div>

          <div className="space-y-2">
            {planDetail.tasks.map((t) => (
              <div
                key={t.id}
                className="flex flex-col gap-2 rounded-lg border border-slate-200 p-3 sm:flex-row sm:items-center sm:justify-between dark:border-slate-800"
              >
                <div className="flex items-start gap-3">
                  <button
                    type="button"
                    onClick={() => toggleTaskDone(t.id, t.status)}
                    className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border ${
                      t.status === "completed"
                        ? "bg-emerald-600 border-emerald-600 text-white"
                        : "border-slate-300"
                    }`}
                  >
                    {t.status === "completed" && <CheckCircle2 className="h-3.5 w-3.5" />}
                  </button>
                  <div>
                    <p className={`text-sm font-medium ${t.status === "completed" ? "line-through text-slate-400" : ""}`}>
                      {t.title}
                    </p>
                    <p className="text-xs text-slate-500">
                      {t.description} · {t.estimated_minutes} min
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 text-xs">
                  <Badge tone={t.priority === "high" ? "danger" : "indigo"}>{t.task_type}</Badge>
                  <input
                    type="date"
                    value={t.scheduled_date}
                    onChange={(e) => rescheduleTask(t.id, e.target.value)}
                    className="rounded border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {assignmentsData && assignmentsData.items.length > 0 && (
        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold">Coach-Assigned Preparation Tasks</h2>
          <div className="space-y-3">
            {assignmentsData.items.map((a) => (
              <div key={a.id} className="rounded-lg border border-slate-200 p-4 space-y-2 dark:border-slate-800">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm">{a.title}</span>
                  <Badge tone={a.status === "completed" ? "success" : "indigo"}>{a.status}</Badge>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">{a.description}</p>
                <p className="text-xs text-slate-500">
                  Assigned by {a.coach_name} {a.due_date ? `· Due ${a.due_date}` : ""}
                </p>
                {a.submissions.map((s) => (
                  <div key={s.id} className="rounded bg-slate-50 p-2.5 text-xs dark:bg-slate-800">
                    <p><strong>Your submission:</strong> {s.submission_notes}</p>
                    {s.coach_review_notes && <p className="mt-1 text-indigo-600"><strong>Coach feedback:</strong> {s.coach_review_notes}</p>}
                  </div>
                ))}
                {a.status === "assigned" && (
                  <div className="flex gap-2 pt-1">
                    <input
                      value={submittingNotes[a.id] || ""}
                      onChange={(e) => setSubmittingNotes((prev) => ({ ...prev, [a.id]: e.target.value }))}
                      placeholder="Write your completion notes or GitHub/solution summary..."
                      className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                    />
                    <Button size="sm" onClick={() => submitAssignment(a.id)}>
                      Submit Task
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

interface CompanyProfile {
  id: number;
  name: string;
  industry: string;
  overview: string;
  available_roles: string[];
  recruitment_stages: { stage: string; details: string }[];
  technical_topics: string[];
  aptitude_topics: string[];
  hr_focus_areas: string[];
  preparation_checklist: string[];
  official_info_note: string;
  updated_at: string;
}

export function CompanyPrepPage() {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const { data, isLoading } = useQuery({
    queryKey: ["companies"],
    queryFn: async () => (await apiClient.get<{ items: CompanyProfile[] }>("/companies")).data,
  });

  const activeId = selectedId || data?.items[0]?.id || null;
  const { data: detail } = useQuery({
    queryKey: ["company-detail", activeId],
    queryFn: async () =>
      (
        await apiClient.get<
          CompanyProfile & {
            practice_questions: { id: number; title: string; difficulty: string }[];
            recommended_assessments: { id: number; title: string; duration_minutes: number }[];
          }
        >(`/companies/${activeId}`)
      ).data,
    enabled: Boolean(activeId),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Company-Specific Preparation"
        subtitle="Explore typical recruitment stages, target topics, checklists, and practice guidance."
      />
      {isLoading ? (
        <SkeletonBlock className="h-64" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-4">
          <Card className="p-4 lg:col-span-1 space-y-1.5">
            {data?.items.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setSelectedId(c.id)}
                className={`flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium ${
                  activeId === c.id
                    ? "bg-indigo-600 text-white"
                    : "hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <Building2 className="h-4 w-4 shrink-0" />
                <span className="truncate">{c.name}</span>
              </button>
            ))}
          </Card>

          {detail && (
            <Card className="p-6 lg:col-span-3 space-y-5">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-xl font-bold">{detail.name}</h2>
                  <Badge tone="indigo">{detail.industry}</Badge>
                </div>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{detail.overview}</p>
                <p className="mt-2 rounded-lg bg-amber-50 p-2.5 text-xs text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                  {detail.official_info_note}
                </p>
              </div>

              <div>
                <h3 className="text-sm font-semibold mb-2">Typical Recruitment Stages</h3>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {detail.recruitment_stages.map((st, i) => (
                    <div key={i} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                      <p className="font-semibold">{i + 1}. {st.stage}</p>
                      <p className="mt-1 text-slate-500">{st.details}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-3 text-xs">
                <div>
                  <p className="font-semibold mb-1.5">Technical Topics</p>
                  <div className="flex flex-wrap gap-1">
                    {detail.technical_topics.map((t) => <Badge key={t} tone="indigo">{t}</Badge>)}
                  </div>
                </div>
                <div>
                  <p className="font-semibold mb-1.5">Aptitude Topics</p>
                  <div className="flex flex-wrap gap-1">
                    {detail.aptitude_topics.map((t) => <Badge key={t}>{t}</Badge>)}
                  </div>
                </div>
                <div>
                  <p className="font-semibold mb-1.5">HR Focus Areas</p>
                  <div className="flex flex-wrap gap-1">
                    {detail.hr_focus_areas.map((t) => <Badge key={t} tone="success">{t}</Badge>)}
                  </div>
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold mb-2">Preparation Checklist</h3>
                <ul className="list-disc pl-5 text-sm space-y-1 text-slate-600 dark:text-slate-300">
                  {detail.preparation_checklist.map((item) => <li key={item}>{item}</li>)}
                </ul>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}

export function JobRolePrepPage() {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const { data, isLoading } = useQuery({
    queryKey: ["job-roles"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; title: string; overview: string }[] }>("/job-roles")).data,
  });

  const activeId = selectedId || data?.items[0]?.id || null;
  const { data: detail } = useQuery({
    queryKey: ["job-role-detail", activeId],
    queryFn: async () =>
      (
        await apiClient.get<{
          id: number;
          title: string;
          overview: string;
          required_skills: string[];
          recommended_subjects: string[];
          preparation_milestones: { milestone: string; target: string }[];
          coverage_percentage: number;
          topic_progress: { topic_id: number; topic_name: string; attempts: number; accuracy: number | null }[];
        }>(`/job-roles/${activeId}`)
      ).data,
    enabled: Boolean(activeId),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Job-Role Preparation Tracks"
        subtitle="Role-aligned skills, milestones, and topic coverage tracking."
      />
      {isLoading ? (
        <SkeletonBlock className="h-64" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-4">
          <Card className="p-4 lg:col-span-1 space-y-1.5">
            {data?.items.map((r) => (
              <button
                key={r.id}
                type="button"
                onClick={() => setSelectedId(r.id)}
                className={`flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium ${
                  activeId === r.id
                    ? "bg-indigo-600 text-white"
                    : "hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <Briefcase className="h-4 w-4 shrink-0" />
                <span className="truncate">{r.title}</span>
              </button>
            ))}
          </Card>

          {detail && (
            <Card className="p-6 lg:col-span-3 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-xl font-bold">{detail.title}</h2>
                <Badge tone="indigo">Track Coverage: {detail.coverage_percentage}%</Badge>
              </div>
              <p className="text-sm text-slate-600 dark:text-slate-300">{detail.overview}</p>

              <div>
                <h3 className="text-sm font-semibold mb-2">Required Skills</h3>
                <div className="flex flex-wrap gap-1.5">
                  {detail.required_skills.map((s) => <Badge key={s} tone="indigo">{s}</Badge>)}
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold mb-2">Role Topic Progress</h3>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {detail.topic_progress.map((tp) => (
                    <div key={tp.topic_id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                      <div className="flex justify-between font-semibold">
                        <span>{tp.topic_name}</span>
                        <span>{tp.accuracy !== null ? `${tp.accuracy}%` : "Not attempted"}</span>
                      </div>
                      <p className="mt-1 text-slate-500">{tp.attempts} attempt(s)</p>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold mb-2">Preparation Milestones</h3>
                <div className="space-y-2">
                  {detail.preparation_milestones.map((m, i) => (
                    <div key={i} className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800">
                      <p className="font-semibold">{m.milestone}</p>
                      <p className="text-slate-500">{m.target}</p>
                    </div>
                  ))}
                </div>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
