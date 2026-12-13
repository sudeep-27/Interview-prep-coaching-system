import React, { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Clock, Download, Flag, PlayCircle } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiClient, getErrorMessage } from "../../api/client";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  PageHeader,
  SkeletonBlock,
} from "../../components/ui";
import { useToast } from "../../hooks/useToast";
import type { PaginatedResult, QuestionItem } from "../../types";

interface AssessmentSummary {
  id: number;
  title: string;
  description: string;
  assessment_type: string;
  difficulty: string;
  duration_minutes: number;
  total_marks: number;
  passing_marks: number;
  negative_marking_ratio: number;
  max_attempts: number;
  question_count: number;
  my_attempts_used: number;
  active_attempt_id: number | null;
}

export function AssessmentCataloguePage() {
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const [typeFilter, setTypeFilter] = useState("");
  const [startingId, setStartingId] = useState<number | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["assessments", typeFilter],
    queryFn: async () => {
      const qs = typeFilter ? `?assessment_type=${typeFilter}` : "";
      return (await apiClient.get<PaginatedResult<AssessmentSummary>>(`/assessments${qs}`)).data;
    },
  });

  const { data: history } = useQuery({
    queryKey: ["assessment-history"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            attempt_id: number;
            assessment_title: string;
            attempt_number: number;
            status: string;
            percentage: number | null;
            passed: boolean | null;
            submitted_at: string | null;
          }[];
        }>("/assessments/history/me")
      ).data,
  });

  const handleStart = async (assessmentId: number) => {
    setStartingId(assessmentId);
    try {
      const res = await apiClient.post<{ attempt_id: number }>(`/assessments/${assessmentId}/start`);
      navigate(`/student/assessments/attempt/${res.data.attempt_id}`);
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    } finally {
      setStartingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Timed Assessment Engine"
        subtitle="Server-timed Technical, Aptitude, HR, Company, and Full-Length Placement Tests."
        actions={
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">All Assessment Types</option>
            <option value="technical">Technical</option>
            <option value="aptitude">Aptitude</option>
            <option value="hr">HR Knowledge</option>
            <option value="company">Company Placement</option>
            <option value="full_length">Full-Length Placement</option>
          </select>
        }
      />

      {isLoading ? (
        <SkeletonBlock className="h-48" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No assessments available" description="No published assessments match your filter." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {data.items.map((a) => (
            <Card key={a.id} className="p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="indigo">{a.assessment_type.replace("_", " ")}</Badge>
                  <Badge>{a.difficulty}</Badge>
                  {a.negative_marking_ratio > 0 && (
                    <Badge tone="warning">-{a.negative_marking_ratio * 100}% negative</Badge>
                  )}
                </div>
                <h3 className="mt-3 text-base font-semibold">{a.title}</h3>
                <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{a.description}</p>
              </div>
              <div className="space-y-3 border-t border-slate-200 pt-3 dark:border-slate-800">
                <div className="flex justify-between text-xs text-slate-500">
                  <span>{a.question_count} questions · {a.duration_minutes} min</span>
                  <span>Attempts: {a.my_attempts_used}/{a.max_attempts}</span>
                </div>
                <Button
                  className="w-full"
                  disabled={startingId === a.id || (a.my_attempts_used >= a.max_attempts && !a.active_attempt_id)}
                  onClick={() => handleStart(a.id)}
                >
                  <PlayCircle className="h-4 w-4" />
                  {a.active_attempt_id
                    ? "Resume Active Attempt"
                    : a.my_attempts_used >= a.max_attempts
                    ? "Attempt Limit Reached"
                    : "Start Assessment"}
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      {history && history.items.length > 0 && (
        <Card className="p-5">
          <h2 className="text-base font-semibold mb-3">Past Assessment Attempts</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs text-slate-500 dark:border-slate-800">
                  <th className="py-2">Assessment</th>
                  <th className="py-2">Attempt</th>
                  <th className="py-2">Status</th>
                  <th className="py-2">Score</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {history.items.map((h) => (
                  <tr key={h.attempt_id} className="border-b border-slate-100 last:border-0 dark:border-slate-800">
                    <td className="py-2.5 font-medium">{h.assessment_title}</td>
                    <td className="py-2.5">#{h.attempt_number}</td>
                    <td className="py-2.5">
                      <Badge tone={h.status === "in_progress" ? "warning" : "neutral"}>{h.status}</Badge>
                    </td>
                    <td className="py-2.5">
                      {h.percentage !== null ? (
                        <Badge tone={h.passed ? "success" : "danger"}>{h.percentage}%</Badge>
                      ) : (
                        "-"
                      )}
                    </td>
                    <td className="py-2.5 text-right">
                      {h.status === "in_progress" ? (
                        <Link to={`/student/assessments/attempt/${h.attempt_id}`} className="text-indigo-600 font-medium">
                          Resume
                        </Link>
                      ) : (
                        <Link to={`/student/assessments/results/${h.attempt_id}`} className="text-indigo-600 font-medium">
                          View Result
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}

interface AttemptQuestion extends QuestionItem {
  question_order: number;
  assessment_marks: number;
  saved_answer?: {
    selected_option_ids: number[];
    submitted_text: string | null;
    is_marked_for_review: boolean;
    is_skipped: boolean;
  } | null;
}

interface AttemptState {
  attempt_id: number;
  assessment_title: string;
  status: string;
  remaining_seconds: number;
  negative_marking_ratio: number;
  questions: AttemptQuestion[];
}

export function AssessmentAttemptPage() {
  const { attemptId } = useParams();
  const navigate = useNavigate();
  const { pushToast } = useToast();
  const [state, setState] = useState<AttemptState | null>(null);
  const [idx, setIdx] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const autoSubmittedRef = useRef(false);

  const loadAttempt = async () => {
    try {
      const res = await apiClient.get<AttemptState>(`/assessments/attempts/${attemptId}`);
      if (res.data.status !== "in_progress") {
        navigate(`/student/assessments/results/${attemptId}`, { replace: true });
        return;
      }
      setState(res.data);
      setRemaining(res.data.remaining_seconds);
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  useEffect(() => {
    loadAttempt();
  }, [attemptId]);

  useEffect(() => {
    if (!state) return;
    const timer = setInterval(() => {
      setRemaining((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          if (!autoSubmittedRef.current) {
            autoSubmittedRef.current = true;
            handleFinalSubmit();
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [state?.attempt_id]);

  const handleFinalSubmit = async () => {
    if (submitting) return;
    setSubmitting(true);
    try {
      await apiClient.post(`/assessments/attempts/${attemptId}/submit`);
      pushToast("Assessment submitted and graded!", "success");
      navigate(`/student/assessments/results/${attemptId}`, { replace: true });
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
      setSubmitting(false);
    }
  };

  const saveAnswer = async (
    q: AttemptQuestion,
    opts: number[],
    text: string | null,
    marked: boolean,
    skipped: boolean
  ) => {
    if (!state) return;
    setState((prev) =>
      prev
        ? {
            ...prev,
            questions: prev.questions.map((item) =>
              item.id === q.id
                ? {
                    ...item,
                    saved_answer: {
                      selected_option_ids: opts,
                      submitted_text: text,
                      is_marked_for_review: marked,
                      is_skipped: skipped,
                    },
                  }
                : item
            ),
          }
        : prev
    );
    try {
      await apiClient.put(`/assessments/attempts/${attemptId}/answer`, {
        question_id: q.id,
        selected_option_ids: opts,
        submitted_text: text,
        is_marked_for_review: marked,
        is_skipped: skipped,
      });
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  if (!state) return <SkeletonBlock className="h-96" />;

  const q = state.questions[idx];
  const saved = q?.saved_answer;
  const mins = Math.floor(remaining / 60);
  const secs = remaining % 60;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div>
          <h1 className="text-lg font-bold">{state.assessment_title}</h1>
          <p className="text-xs text-slate-500">
            Question {idx + 1} of {state.questions.length} · Auto-save enabled
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-bold ${remaining < 120 ? "bg-rose-100 text-rose-700" : "bg-indigo-50 text-indigo-700"}`}>
            <Clock className="h-4 w-4" />
            {String(mins).padStart(2, "0")}:{String(secs).padStart(2, "0")}
          </div>
          <Button variant="primary" onClick={() => setConfirmOpen(true)}>
            Submit Assessment
          </Button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-4">
        <Card className="p-6 lg:col-span-3 space-y-5">
          {q && (
            <>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Badge tone="indigo">{q.topic_name}</Badge>
                  <Badge>{q.assessment_marks} mark(s)</Badge>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() =>
                    saveAnswer(
                      q,
                      saved?.selected_option_ids || [],
                      saved?.submitted_text || null,
                      !(saved?.is_marked_for_review ?? false),
                      saved?.is_skipped ?? false
                    )
                  }
                >
                  <Flag className="h-3.5 w-3.5" />
                  {saved?.is_marked_for_review ? "Marked for Review" : "Mark for Review"}
                </Button>
              </div>

              <div>
                <h2 className="text-base font-semibold">{q.title}</h2>
                <p className="mt-2 whitespace-pre-line text-sm text-slate-700 dark:text-slate-300">
                  {q.description}
                </p>
              </div>

              {q.options.length > 0 ? (
                <div className="space-y-2.5">
                  {q.options.map((opt) => {
                    const selected = saved?.selected_option_ids || [];
                    const isChecked = selected.includes(opt.id);
                    const nextOpts =
                      q.question_type === "msq"
                        ? isChecked
                          ? selected.filter((x) => x !== opt.id)
                          : [...selected, opt.id]
                        : [opt.id];

                    return (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() =>
                          saveAnswer(q, nextOpts, null, saved?.is_marked_for_review ?? false, false)
                        }
                        className={`flex w-full items-center gap-3 rounded-lg border p-3.5 text-left text-sm ${
                          isChecked
                            ? "border-indigo-600 bg-indigo-50 dark:bg-indigo-950/40"
                            : "border-slate-200 dark:border-slate-700"
                        }`}
                      >
                        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-xs font-bold">
                          {opt.option_key}
                        </span>
                        <span>{opt.option_text}</span>
                      </button>
                    );
                  })}
                </div>
              ) : (
                <textarea
                  rows={4}
                  value={saved?.submitted_text || ""}
                  onChange={(e) =>
                    saveAnswer(q, [], e.target.value, saved?.is_marked_for_review ?? false, false)
                  }
                  placeholder="Enter your answer..."
                  className="w-full rounded-lg border border-slate-300 p-3 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              )}

              <div className="flex flex-wrap justify-between gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
                <Button size="sm" variant="secondary" disabled={idx === 0} onClick={() => setIdx((i) => i - 1)}>
                  Previous
                </Button>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      saveAnswer(q, [], null, saved?.is_marked_for_review ?? false, true);
                      if (idx < state.questions.length - 1) setIdx((i) => i + 1);
                    }}
                  >
                    Skip Question
                  </Button>
                  <Button
                    size="sm"
                    disabled={idx >= state.questions.length - 1}
                    onClick={() => setIdx((i) => i + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </Card>

        <Card className="p-4">
          <h3 className="text-sm font-semibold mb-3">Question Palette</h3>
          <div className="grid grid-cols-5 gap-2">
            {state.questions.map((item, i) => {
              const ans = item.saved_answer;
              const answered = Boolean(
                ans && !ans.is_skipped && ((ans.selected_option_ids?.length || 0) > 0 || ans.submitted_text?.trim())
              );
              const marked = Boolean(ans?.is_marked_for_review);
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setIdx(i)}
                  className={`h-9 rounded-lg text-xs font-bold border ${
                    i === idx
                      ? "bg-indigo-600 text-white border-indigo-600"
                      : marked
                      ? "bg-amber-100 text-amber-900 border-amber-400"
                      : answered
                      ? "bg-emerald-100 text-emerald-900 border-emerald-400"
                      : "bg-slate-50 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-200"
                  }`}
                >
                  {i + 1}
                </button>
              );
            })}
          </div>
          <div className="mt-4 space-y-1 text-xs text-slate-500">
            <p>Green: Answered</p>
            <p>Amber: Marked for review</p>
            <p>Grey: Unanswered / Skipped</p>
          </div>
        </Card>
      </div>

      <ConfirmDialog
        open={confirmOpen}
        title="Submit Assessment?"
        message="Once submitted, your answers are finalized and cannot be modified."
        confirmLabel={submitting ? "Submitting..." : "Submit Now"}
        onConfirm={handleFinalSubmit}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}

interface ResultPayload {
  attempt_id: number;
  assessment_title: string;
  score_obtained: number;
  max_score: number;
  percentage: number;
  passed: boolean;
  passing_marks: number;
  correct_count: number;
  incorrect_count: number;
  unanswered_count: number;
  time_taken_seconds: number;
  topic_breakdown: {
    topic_name: string;
    total: number;
    correct: number;
    accuracy: number;
    score_obtained: number;
    max_score: number;
  }[];
  answers_released: boolean;
  review: (QuestionItem & {
    student_answer?: {
      selected_option_ids: number[];
      submitted_text: string | null;
      is_correct: boolean | null;
      marks_awarded: number;
    } | null;
  })[];
}

export function AssessmentResultPage() {
  const { attemptId } = useParams();
  const { data, isLoading } = useQuery({
    queryKey: ["assessment-result", attemptId],
    queryFn: async () => (await apiClient.get<ResultPayload>(`/assessments/attempts/${attemptId}/result`)).data,
  });

  if (isLoading) return <SkeletonBlock className="h-80" />;
  if (!data) return <EmptyState title="Result not found" description="Could not load assessment result." />;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Assessment Result: ${data.assessment_title}`}
        breadcrumbs={[
          { label: "Assessments", to: "/student/assessments" },
          { label: `Attempt #${data.attempt_id}` },
        ]}
        actions={
          <a
            href={`/api/v1/reports/student/assessments/${data.attempt_id}.pdf`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <Download className="h-4 w-4" /> Download Report PDF
          </a>
        }
      />

      <div className="grid gap-4 sm:grid-cols-4">
        <Card className="p-5">
          <p className="text-xs uppercase text-slate-500">Score</p>
          <p className="mt-1 text-2xl font-bold">
            {data.score_obtained} / {data.max_score}
          </p>
          <Badge tone={data.passed ? "success" : "danger"}>{data.passed ? "Passed" : "Did Not Pass"}</Badge>
        </Card>
        <Card className="p-5">
          <p className="text-xs uppercase text-slate-500">Percentage</p>
          <p className="mt-1 text-2xl font-bold">{data.percentage}%</p>
          <p className="text-xs text-slate-500">Pass marks: {data.passing_marks}</p>
        </Card>
        <Card className="p-5">
          <p className="text-xs uppercase text-slate-500">Accuracy Breakdown</p>
          <p className="mt-1 text-lg font-bold text-emerald-600">{data.correct_count} Correct</p>
          <p className="text-xs text-slate-500">
            {data.incorrect_count} Wrong · {data.unanswered_count} Unanswered
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs uppercase text-slate-500">Time Taken</p>
          <p className="mt-1 text-2xl font-bold">{Math.round(data.time_taken_seconds / 60)} min</p>
          <p className="text-xs text-slate-500">{data.time_taken_seconds} seconds total</p>
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-3">Topic-Wise Score Breakdown</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs text-slate-500 dark:border-slate-800">
                <th className="py-2">Topic</th>
                <th className="py-2">Correct</th>
                <th className="py-2">Accuracy</th>
                <th className="py-2">Marks</th>
              </tr>
            </thead>
            <tbody>
              {data.topic_breakdown.map((tb) => (
                <tr key={tb.topic_name} className="border-b border-slate-100 last:border-0 dark:border-slate-800">
                  <td className="py-2 font-medium">{tb.topic_name}</td>
                  <td className="py-2">
                    {tb.correct}/{tb.total}
                  </td>
                  <td className="py-2">{tb.accuracy}%</td>
                  <td className="py-2">
                    {tb.score_obtained}/{tb.max_score}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {data.answers_released && (
        <div className="space-y-3">
          <h2 className="text-lg font-semibold">Detailed Answer Review</h2>
          {data.review.map((item, i) => (
            <Card key={item.id} className="p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">
                  Q{i + 1}. {item.title}
                </span>
                <Badge
                  tone={
                    item.student_answer?.is_correct === true
                      ? "success"
                      : item.student_answer?.is_correct === false
                      ? "danger"
                      : "neutral"
                  }
                >
                  {item.student_answer?.is_correct === true
                    ? `+${item.student_answer.marks_awarded}`
                    : item.student_answer?.is_correct === false
                    ? `${item.student_answer.marks_awarded}`
                    : "Unanswered"}
                </Badge>
              </div>
              <p className="text-sm text-slate-600 dark:text-slate-300">{item.description}</p>
              <div className="grid gap-2 sm:grid-cols-2 pt-1">
                {item.options.map((opt) => {
                  const chosen = item.student_answer?.selected_option_ids?.includes(opt.id);
                  return (
                    <div
                      key={opt.id}
                      className={`rounded-lg border p-2 text-xs ${
                        opt.is_correct
                          ? "border-emerald-500 bg-emerald-50 dark:bg-emerald-950/30"
                          : chosen
                          ? "border-rose-500 bg-rose-50 dark:bg-rose-950/30"
                          : "border-slate-200 dark:border-slate-700"
                      }`}
                    >
                      <strong>{opt.option_key}.</strong> {opt.option_text}
                      {opt.is_correct && " (Correct)"}
                      {chosen && !opt.is_correct && " (Your Choice)"}
                    </div>
                  );
                })}
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-400 pt-1">
                <strong>Explanation:</strong> {item.explanation}
              </p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
