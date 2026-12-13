import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, CheckCircle2, Flag, Play, RefreshCw, Search, XCircle } from "lucide-react";
import { useSearchParams } from "react-router-dom";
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
import type { CategoryItem, PaginatedResult, QuestionItem } from "../../types";

export function QuestionBankPage() {
  const { pushToast } = useToast();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [domainType, setDomainType] = useState("");
  const [topicId, setTopicId] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [questionType, setQuestionType] = useState("");
  const [sortBy, setSortBy] = useState("newest");
  const [page, setPage] = useState(1);
  const [reportTarget, setReportTarget] = useState<QuestionItem | null>(null);
  const [reportReason, setReportReason] = useState("Incorrect answer or explanation");
  const [reportDetails, setReportDetails] = useState("");

  const { data: catData } = useQuery({
    queryKey: ["categories"],
    queryFn: async () => (await apiClient.get<{ items: CategoryItem[] }>("/questions/categories")).data,
  });

  const allTopics = (catData?.items || []).flatMap((c) => c.topics);

  const { data, isLoading } = useQuery({
    queryKey: ["questions", search, domainType, topicId, difficulty, questionType, sortBy, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page), page_size: "12", sort_by: sortBy });
      if (search.trim()) params.set("search", search.trim());
      if (domainType) params.set("domain_type", domainType);
      if (topicId) params.set("topic_id", topicId);
      if (difficulty) params.set("difficulty", difficulty);
      if (questionType) params.set("question_type", questionType);
      return (await apiClient.get<PaginatedResult<QuestionItem>>(`/questions?${params.toString()}`)).data;
    },
  });

  const toggleBookmark = useMutation({
    mutationFn: async (q: QuestionItem) => {
      if (q.is_bookmarked) {
        await apiClient.delete(`/questions/${q.id}/bookmark`);
      } else {
        await apiClient.post(`/questions/${q.id}/bookmark`, {});
      }
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["questions"] });
      qc.invalidateQueries({ queryKey: ["bookmarks"] });
    },
    onError: (err) => pushToast(getErrorMessage(err), "error"),
  });

  const submitReport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reportTarget) return;
    try {
      await apiClient.post(`/questions/${reportTarget.id}/report`, {
        reason: reportReason,
        details: reportDetails,
      });
      pushToast("Question issue reported to administrators.", "success");
      setReportTarget(null);
      setReportDetails("");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Question Bank"
        subtitle="Browse Technical, Aptitude, and HR questions. Answers remain hidden until you submit in Practice."
      />

      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search questions..."
              className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <select
            value={domainType}
            onChange={(e) => {
              setDomainType(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">All Categories</option>
            <option value="technical">Technical</option>
            <option value="aptitude">Aptitude</option>
            <option value="hr">HR & Behavioural</option>
          </select>
          <select
            value={topicId}
            onChange={(e) => {
              setTopicId(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">All Topics</option>
            {allTopics.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
          <select
            value={difficulty}
            onChange={(e) => {
              setDifficulty(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">All Difficulties</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="newest">Newest First</option>
            <option value="difficulty_asc">Difficulty (A-Z)</option>
            <option value="title">Title (A-Z)</option>
          </select>
        </div>
      </Card>

      {isLoading ? (
        <SkeletonBlock className="h-64" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No questions match filters" description="Try clearing one or more search filters." />
      ) : (
        <div className="space-y-3">
          {data.items.map((q) => (
            <Card key={q.id} className="p-5">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="indigo">{q.topic_name || q.category_name}</Badge>
                    <Badge
                      tone={
                        q.difficulty === "easy" ? "success" : q.difficulty === "hard" ? "danger" : "warning"
                      }
                    >
                      {q.difficulty}
                    </Badge>
                    <Badge>{q.question_type.replace("_", " ")}</Badge>
                  </div>
                  <h3 className="text-base font-semibold text-slate-900 dark:text-white">{q.title}</h3>
                  <p className="text-sm text-slate-600 dark:text-slate-300">{q.description}</p>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => toggleBookmark.mutate(q)}
                    aria-label={q.is_bookmarked ? "Remove bookmark" : "Bookmark question"}
                  >
                    <Bookmark className={`h-4 w-4 ${q.is_bookmarked ? "fill-indigo-600 text-indigo-600" : ""}`} />
                    {q.is_bookmarked ? "Saved" : "Save"}
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => setReportTarget(q)}>
                    <Flag className="h-4 w-4" /> Report
                  </Button>
                </div>
              </div>
            </Card>
          ))}

          <div className="flex items-center justify-between pt-2">
            <span className="text-xs text-slate-500">
              Page {data.page} of {Math.max(1, data.total_pages)} ({data.total} questions)
            </span>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                Previous
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </div>
      )}

      {reportTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
          <Card className="w-full max-w-md p-6">
            <h3 className="text-lg font-semibold">Report Question #{reportTarget.id}</h3>
            <form onSubmit={submitReport} className="mt-4 space-y-3">
              <input
                required
                value={reportReason}
                onChange={(e) => setReportReason(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
              <textarea
                required
                rows={3}
                value={reportDetails}
                onChange={(e) => setReportDetails(e.target.value)}
                placeholder="Describe the issue clearly..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
              <div className="flex justify-end gap-2">
                <Button type="button" variant="secondary" onClick={() => setReportTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit">Submit Report</Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}

interface PracticeSessionPayload {
  id: number;
  mode: string;
  title: string;
  status: string;
  total_questions: number;
  attempted_count: number;
  correct_count: number;
  questions: (QuestionItem & {
    attempt?: {
      id: number;
      selected_option_ids: number[];
      submitted_text: string | null;
      is_correct: boolean | null;
      marks_awarded: number;
      evaluation_status: string;
    } | null;
  })[];
}

export function PracticeWorkspacePage() {
  const { pushToast } = useToast();
  const [searchParams] = useSearchParams();
  const [mode, setMode] = useState("topic");
  const [topicId, setTopicId] = useState(searchParams.get("topic_id") || "");
  const [difficulty, setDifficulty] = useState(searchParams.get("difficulty") || "");
  const [count, setCount] = useState(5);
  const [session, setSession] = useState<PracticeSessionPayload | null>(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [selectedOpts, setSelectedOpts] = useState<number[]>([]);
  const [textAnswer, setTextAnswer] = useState("");
  const [startTimeMs, setStartTimeMs] = useState<number>(Date.now());
  const [submitting, setSubmitting] = useState(false);

  const { data: catData } = useQuery({
    queryKey: ["categories"],
    queryFn: async () => (await apiClient.get<{ items: CategoryItem[] }>("/questions/categories")).data,
  });

  const { data: historyData, refetch: refetchHistory } = useQuery({
    queryKey: ["practice-history"],
    queryFn: async () =>
      (await apiClient.get<PaginatedResult<{ id: number; title: string; mode: string; attempted_count: number; total_questions: number; correct_count: number; status: string }>>("/practice/history")).data,
  });

  const allTopics = (catData?.items || []).flatMap((c) => c.topics);

  const startSession = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiClient.post<PracticeSessionPayload>("/practice/sessions", {
        mode,
        topic_id: topicId ? Number(topicId) : null,
        difficulty: difficulty || null,
        question_count: Number(count),
        hide_answers_until_submit: true,
      });
      setSession(res.data);
      setCurrentIdx(0);
      setSelectedOpts([]);
      setTextAnswer("");
      setStartTimeMs(Date.now());
      refetchHistory();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const resumeSession = async (id: number) => {
    try {
      const res = await apiClient.get<PracticeSessionPayload>(`/practice/sessions/${id}`);
      setSession(res.data);
      setCurrentIdx(0);
      setSelectedOpts([]);
      setTextAnswer("");
      setStartTimeMs(Date.now());
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const currentQ = session?.questions[currentIdx];

  useEffect(() => {
    setSelectedOpts(currentQ?.attempt?.selected_option_ids || []);
    setTextAnswer(currentQ?.attempt?.submitted_text || "");
    setStartTimeMs(Date.now());
  }, [currentIdx, currentQ?.id]);

  const handleSubmitAttempt = async () => {
    if (!session || !currentQ) return;
    setSubmitting(true);
    try {
      const elapsed = Math.max(1, Math.round((Date.now() - startTimeMs) / 1000));
      await apiClient.post("/practice/attempt", {
        question_id: currentQ.id,
        practice_session_id: session.id,
        selected_option_ids: selectedOpts,
        submitted_text: textAnswer || null,
        time_taken_seconds: elapsed,
      });
      const updated = await apiClient.get<PracticeSessionPayload>(`/practice/sessions/${session.id}`);
      setSession(updated.data);
      refetchHistory();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    } finally {
      setSubmitting(false);
    }
  };

  const toggleOpt = (optId: number, isMsq: boolean) => {
    if (currentQ?.attempt) return;
    if (isMsq) {
      setSelectedOpts((prev) =>
        prev.includes(optId) ? prev.filter((x) => x !== optId) : [...prev, optId]
      );
    } else {
      setSelectedOpts([optId]);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Practice Workspace"
        subtitle="Configure focused drills with immediate step-by-step explanations after submission."
      />

      {!session ? (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="p-6 lg:col-span-2">
            <h2 className="text-base font-semibold mb-4">Start New Practice Session</h2>
            <form onSubmit={startSession} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium">Practice Mode</label>
                  <select
                    value={mode}
                    onChange={(e) => setMode(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="topic">Topic-wise Practice</option>
                    <option value="difficulty">Difficulty-wise Practice</option>
                    <option value="random">Random Mixed Drill</option>
                    <option value="incorrect">Previously Incorrect Questions</option>
                    <option value="bookmarked">Bookmarked Questions</option>
                    <option value="unattempted">Unattempted Questions</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium">Number of Questions</label>
                  <input
                    type="number"
                    min={1}
                    max={50}
                    value={count}
                    onChange={(e) => setCount(Number(e.target.value))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium">Topic Filter (optional)</label>
                  <select
                    value={topicId}
                    onChange={(e) => setTopicId(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="">Any Topic</option>
                    {allTopics.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium">Difficulty (optional)</label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="">Any Difficulty</option>
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                  </select>
                </div>
              </div>
              <Button type="submit">
                <Play className="h-4 w-4" /> Launch Practice Session
              </Button>
            </form>
          </Card>

          <Card className="p-6">
            <h2 className="text-base font-semibold mb-3">Recent Sessions</h2>
            {!historyData || historyData.items.length === 0 ? (
              <p className="text-sm text-slate-500">No previous practice sessions yet.</p>
            ) : (
              <div className="space-y-2.5">
                {historyData.items.slice(0, 6).map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => resumeSession(s.id)}
                    className="w-full rounded-lg border border-slate-200 p-3 text-left text-sm hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800"
                  >
                    <div className="flex justify-between font-medium">
                      <span className="truncate">{s.title}</span>
                      <Badge tone={s.status === "completed" ? "success" : "indigo"}>
                        {s.correct_count}/{s.total_questions}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Attempted {s.attempted_count}/{s.total_questions}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </Card>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <Button size="sm" variant="secondary" onClick={() => setSession(null)}>
                Back to Setup
              </Button>
              <span className="text-sm font-medium">
                {session.title} · Score: {session.correct_count}/{session.total_questions}
              </span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {session.questions.map((q, i) => (
                <button
                  key={q.id}
                  type="button"
                  onClick={() => setCurrentIdx(i)}
                  className={`h-8 w-8 rounded-md text-xs font-semibold border ${
                    i === currentIdx
                      ? "bg-indigo-600 text-white border-indigo-600"
                      : q.attempt?.is_correct === true
                      ? "bg-emerald-50 text-emerald-700 border-emerald-300"
                      : q.attempt?.is_correct === false
                      ? "bg-rose-50 text-rose-700 border-rose-300"
                      : q.attempt
                      ? "bg-indigo-50 text-indigo-700 border-indigo-200"
                      : "bg-white text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-200"
                  }`}
                >
                  {i + 1}
                </button>
              ))}
            </div>
          </div>

          {currentQ && (
            <Card className="p-6 space-y-5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="indigo">{currentQ.topic_name}</Badge>
                <Badge>{currentQ.difficulty}</Badge>
                <Badge>{currentQ.question_type.replace("_", " ")}</Badge>
              </div>
              <div>
                <h2 className="text-lg font-semibold text-slate-900 dark:text-white">{currentQ.title}</h2>
                <p className="mt-2 whitespace-pre-line text-sm text-slate-700 dark:text-slate-300">
                  {currentQ.description}
                </p>
              </div>

              {currentQ.options.length > 0 ? (
                <div className="space-y-2.5">
                  {currentQ.options.map((opt) => {
                    const checked = selectedOpts.includes(opt.id);
                    const revealed = Boolean(currentQ.attempt);
                    const style =
                      revealed && opt.is_correct
                        ? "border-emerald-500 bg-emerald-50 dark:bg-emerald-950/40"
                        : revealed && checked && !opt.is_correct
                        ? "border-rose-500 bg-rose-50 dark:bg-rose-950/40"
                        : checked
                        ? "border-indigo-600 bg-indigo-50/70 dark:bg-indigo-950/40"
                        : "border-slate-200 dark:border-slate-700";

                    return (
                      <button
                        key={opt.id}
                        type="button"
                        disabled={revealed}
                        onClick={() => toggleOpt(opt.id, currentQ.question_type === "msq")}
                        className={`flex w-full items-center gap-3 rounded-lg border p-3.5 text-left text-sm transition-colors ${style}`}
                      >
                        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-slate-300 text-xs font-bold">
                          {opt.option_key}
                        </span>
                        <span className="flex-1">{opt.option_text}</span>
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div>
                  <label className="block text-sm font-medium mb-1">Your Answer</label>
                  <textarea
                    rows={4}
                    disabled={Boolean(currentQ.attempt)}
                    value={textAnswer}
                    onChange={(e) => setTextAnswer(e.target.value)}
                    placeholder="Write your concise response here..."
                    className="w-full rounded-lg border border-slate-300 p-3 text-sm dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
              )}

              {!currentQ.attempt ? (
                <div className="flex justify-end">
                  <Button
                    disabled={submitting || (currentQ.options.length > 0 ? selectedOpts.length === 0 : !textAnswer.trim())}
                    onClick={handleSubmitAttempt}
                  >
                    {submitting ? "Submitting..." : "Submit Answer"}
                  </Button>
                </div>
              ) : (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 space-y-2 dark:border-slate-800 dark:bg-slate-800/60">
                  <div className="flex items-center gap-2 font-semibold text-sm">
                    {currentQ.attempt.is_correct === true ? (
                      <>
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                        <span className="text-emerald-700 dark:text-emerald-300">Correct Answer!</span>
                      </>
                    ) : currentQ.attempt.is_correct === false ? (
                      <>
                        <XCircle className="h-4 w-4 text-rose-600" />
                        <span className="text-rose-700 dark:text-rose-300">Incorrect Answer</span>
                      </>
                    ) : (
                      <span className="text-indigo-700 dark:text-indigo-300">
                        Recorded ({currentQ.attempt.evaluation_status.replace("_", " ")})
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-slate-700 dark:text-slate-300">
                    <strong>Explanation:</strong> {currentQ.explanation}
                  </p>
                  {currentQ.reference_solution && (
                    <p className="text-sm text-slate-700 dark:text-slate-300">
                      <strong>Reference Answer:</strong> {currentQ.reference_solution}
                    </p>
                  )}
                </div>
              )}

              <div className="flex justify-between pt-2 border-t border-slate-200 dark:border-slate-800">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={currentIdx === 0}
                  onClick={() => setCurrentIdx((i) => i - 1)}
                >
                  Previous Question
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={currentIdx >= session.questions.length - 1}
                  onClick={() => setCurrentIdx((i) => i + 1)}
                >
                  Next Question
                </Button>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}

export function BookmarksPage() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["bookmarks"],
    queryFn: async () => (await apiClient.get<PaginatedResult<QuestionItem>>("/questions/bookmarks")).data,
  });

  const remove = async (id: number) => {
    await apiClient.delete(`/questions/${id}/bookmark`);
    qc.invalidateQueries({ queryKey: ["bookmarks"] });
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Bookmarked Questions" subtitle="Questions saved for quick review." />
      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No bookmarked questions" description="Save questions from the Question Bank to review them here." />
      ) : (
        <div className="space-y-3">
          {data.items.map((q) => (
            <Card key={q.id} className="p-4 flex items-start justify-between gap-4">
              <div>
                <div className="flex gap-2 mb-1">
                  <Badge tone="indigo">{q.topic_name}</Badge>
                  <Badge>{q.difficulty}</Badge>
                </div>
                <p className="font-semibold">{q.title}</p>
                <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">{q.description}</p>
              </div>
              <Button size="sm" variant="secondary" onClick={() => remove(q.id)}>
                Remove
              </Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function RevisionQueuePage() {
  const { data, isLoading } = useQuery({
    queryKey: ["revision-queue"],
    queryFn: async () =>
      (await apiClient.get<{ items: (QuestionItem & { incorrect_attempts: number })[] }>("/practice/revision-queue")).data,
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Revision Queue"
        subtitle="Questions you answered incorrectly and have not yet re-answered accurately."
      />
      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          icon={<RefreshCw className="h-5 w-5" />}
          title="Revision queue is clear"
          description="Great work! Incorrectly answered practice questions will automatically appear here for targeted revision."
        />
      ) : (
        <div className="space-y-3">
          {data.items.map((q) => (
            <Card key={q.id} className="p-5 space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Badge tone="danger">{q.incorrect_attempts} missed attempt(s)</Badge>
                  <Badge tone="indigo">{q.topic_name}</Badge>
                </div>
                <Badge>{q.difficulty}</Badge>
              </div>
              <h3 className="font-semibold">{q.title}</h3>
              <p className="text-sm text-slate-600 dark:text-slate-300">{q.description}</p>
              <p className="text-sm rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                <strong>Explanation:</strong> {q.explanation}
              </p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
