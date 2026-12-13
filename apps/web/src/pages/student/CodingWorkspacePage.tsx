import React, { useEffect, useState } from "react";
import Editor from "@monaco-editor/react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Code2, Play, Send } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { apiClient, getErrorMessage } from "../../api/client";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  SkeletonBlock,
} from "../../components/ui";
import { useTheme } from "../../hooks/useTheme";
import { useToast } from "../../hooks/useToast";
import type { PaginatedResult } from "../../types";

interface CodingProblemSummary {
  id: number;
  title: string;
  problem_type: "coding" | "sql";
  difficulty: string;
  supported_languages: string[];
  solved: boolean;
}

interface CodingProblemDetail extends CodingProblemSummary {
  problem_statement: string;
  input_format: string;
  output_format: string;
  constraints_text: string;
  starter_code: Record<string, string>;
  sql_setup_script?: string | null;
  time_limit_ms: number;
  sample_test_cases: {
    id: number;
    input_data: string;
    expected_output: string;
    explanation?: string | null;
  }[];
  submissions: {
    id: number;
    language: string;
    verdict: string;
    passed_test_cases: number;
    total_test_cases: number;
    execution_time_ms?: number | null;
    stdout_preview?: string | null;
    stderr_preview?: string | null;
    coach_feedback?: string | null;
    created_at: string;
  }[];
}

export function CodingWorkspacePage() {
  const { problemId } = useParams();
  const { theme } = useTheme();
  const { pushToast } = useToast();
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [selectedId, setSelectedId] = useState<number | null>(problemId ? Number(problemId) : null);
  const [language, setLanguage] = useState("python");
  const [code, setCode] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: caps } = useQuery({
    queryKey: ["coding-capabilities"],
    queryFn: async () =>
      (
        await apiClient.get<{
          docker_available: boolean;
          docker_message: string;
          sql_sandbox_available: boolean;
          sql_sandbox_message: string;
        }>("/coding/capabilities")
      ).data,
  });

  const { data: listData, isLoading: listLoading } = useQuery({
    queryKey: ["coding-problems", typeFilter],
    queryFn: async () => {
      const qs = typeFilter ? `?problem_type=${typeFilter}&page_size=60` : "?page_size=60";
      return (await apiClient.get<PaginatedResult<CodingProblemSummary>>(`/coding/problems${qs}`)).data;
    },
  });

  useEffect(() => {
    if (!selectedId && listData?.items.length) {
      setSelectedId(listData.items[0].id);
    }
  }, [listData, selectedId]);

  const {
    data: detail,
    isLoading: detailLoading,
    refetch: refetchDetail,
  } = useQuery({
    queryKey: ["coding-problem", selectedId],
    queryFn: async () => (await apiClient.get<CodingProblemDetail>(`/coding/problems/${selectedId}`)).data,
    enabled: Boolean(selectedId),
  });

  useEffect(() => {
    if (!detail) return;
    const defaultLang = detail.supported_languages[0] || "python";
    setLanguage(defaultLang);
    setCode(detail.starter_code[defaultLang] || "");
  }, [detail?.id]);

  const handleLanguageChange = (newLang: string) => {
    setLanguage(newLang);
    if (detail?.starter_code[newLang]) {
      setCode(detail.starter_code[newLang]);
    }
  };

  const submitSolution = async (mode: "automated" | "coach_review") => {
    if (!detail) return;
    setSubmitting(true);
    try {
      const res = await apiClient.post<{ verdict: string; message?: string }>(
        `/coding/problems/${detail.id}/submit`,
        {
          language,
          source_code: code,
          submission_mode: mode,
        }
      );
      pushToast(res.data.message || `Submission verdict: ${res.data.verdict}`, res.data.verdict === "ACCEPTED" ? "success" : "info");
      await refetchDetail();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    } finally {
      setSubmitting(false);
    }
  };

  const canAutoRun = detail?.problem_type === "sql" ? Boolean(caps?.sql_sandbox_available) : Boolean(caps?.docker_available);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Coding & SQL Practice Workspace"
        subtitle="Solve algorithmic coding problems and SQL queries with real test-case verification."
        actions={
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">All Problems (Coding & SQL)</option>
            <option value="coding">Coding (Python / Java / C / C++)</option>
            <option value="sql">SQL Queries</option>
          </select>
        }
      />

      {caps && !caps.docker_available && (
        <Card className="border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Automated Docker Runner Unavailable for C / C++ / Java / Python</p>
              <p className="text-xs mt-0.5">
                {caps.docker_message} SQL exercises still execute live inside the isolated SQLite sandbox, and
                all coding problems support <strong>Submit for Coach Review</strong>.
              </p>
            </div>
          </div>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-4">
        <Card className="p-4 lg:col-span-1 max-h-[75vh] overflow-y-auto">
          <h2 className="text-sm font-semibold mb-3">Problems ({listData?.total || 0})</h2>
          {listLoading ? (
            <SkeletonBlock className="h-48" />
          ) : (
            <div className="space-y-1.5">
              {listData?.items.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setSelectedId(p.id)}
                  className={`w-full rounded-lg border p-2.5 text-left text-xs transition-colors ${
                    selectedId === p.id
                      ? "border-indigo-600 bg-indigo-50 dark:bg-indigo-950/40"
                      : "border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="font-semibold truncate">{p.title}</span>
                    {p.solved && <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />}
                  </div>
                  <div className="mt-1 flex gap-1.5">
                    <Badge tone="indigo">{p.problem_type.toUpperCase()}</Badge>
                    <Badge>{p.difficulty}</Badge>
                  </div>
                </button>
              ))}
            </div>
          )}
        </Card>

        <div className="lg:col-span-3 space-y-4">
          {detailLoading ? (
            <SkeletonBlock className="h-96" />
          ) : !detail ? (
            <EmptyState icon={<Code2 className="h-5 w-5" />} title="Select a problem" description="Choose a coding or SQL exercise from the left panel." />
          ) : (
            <>
              <Card className="p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold">{detail.title}</h2>
                    <div className="mt-1 flex gap-2">
                      <Badge tone="indigo">{detail.problem_type.toUpperCase()}</Badge>
                      <Badge>{detail.difficulty}</Badge>
                      <Badge>Time Limit: {detail.time_limit_ms}ms</Badge>
                    </div>
                  </div>
                  <select
                    value={language}
                    onChange={(e) => handleLanguageChange(e.target.value)}
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
                  >
                    {detail.supported_languages.map((lang) => (
                      <option key={lang} value={lang}>
                        {lang.toUpperCase()}
                      </option>
                    ))}
                  </select>
                </div>

                <p className="text-sm whitespace-pre-line text-slate-700 dark:text-slate-300">
                  {detail.problem_statement}
                </p>
                <div className="grid gap-3 sm:grid-cols-3 text-xs bg-slate-50 p-3 rounded-lg dark:bg-slate-800">
                  <div>
                    <p className="font-semibold">Input Format</p>
                    <p className="mt-1 text-slate-600 dark:text-slate-300">{detail.input_format}</p>
                  </div>
                  <div>
                    <p className="font-semibold">Output Format</p>
                    <p className="mt-1 text-slate-600 dark:text-slate-300">{detail.output_format}</p>
                  </div>
                  <div>
                    <p className="font-semibold">Constraints</p>
                    <p className="mt-1 text-slate-600 dark:text-slate-300">{detail.constraints_text}</p>
                  </div>
                </div>

                {detail.sql_setup_script && (
                  <details className="text-xs">
                    <summary className="cursor-pointer font-semibold text-indigo-600">
                      View SQL Schema & Sample Table Data
                    </summary>
                    <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-900 p-3 text-slate-100">
                      {detail.sql_setup_script}
                    </pre>
                  </details>
                )}

                {detail.sample_test_cases.length > 0 && (
                  <div className="space-y-2">
                    <p className="text-xs font-semibold uppercase text-slate-500">Sample Test Cases</p>
                    {detail.sample_test_cases.map((tc) => (
                      <div key={tc.id} className="grid gap-2 sm:grid-cols-2 rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800">
                        <div>
                          <span className="font-semibold">Input:</span>
                          <pre className="mt-1 whitespace-pre-wrap">{tc.input_data || "(none)"}</pre>
                        </div>
                        <div>
                          <span className="font-semibold">Expected Output:</span>
                          <pre className="mt-1 whitespace-pre-wrap">{tc.expected_output}</pre>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              <Card className="overflow-hidden">
                <div className="h-72 border-b border-slate-200 dark:border-slate-800">
                  <Editor
                    height="100%"
                    language={language === "cpp" ? "cpp" : language}
                    theme={theme === "dark" ? "vs-dark" : "light"}
                    value={code}
                    onChange={(val) => setCode(val || "")}
                    options={{ minimap: { enabled: false }, fontSize: 13, automaticLayout: true }}
                  />
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 p-4">
                  <span className="text-xs text-slate-500">
                    {detail.problem_type === "sql"
                      ? "Executes in isolated read-only SQLite sandbox."
                      : canAutoRun
                      ? "Executes inside isolated Docker container (--network none)."
                      : "Docker unavailable — submit for manual coach review."}
                  </span>
                  <div className="flex gap-2">
                    <Button
                      variant="secondary"
                      disabled={submitting || !code.trim()}
                      onClick={() => submitSolution("coach_review")}
                    >
                      <Send className="h-4 w-4" /> Submit for Coach Review
                    </Button>
                    <Button
                      disabled={submitting || !code.trim() || !canAutoRun}
                      onClick={() => submitSolution("automated")}
                    >
                      <Play className="h-4 w-4" /> {submitting ? "Running..." : "Run & Judge"}
                    </Button>
                  </div>
                </div>
              </Card>

              {detail.submissions.length > 0 && (
                <Card className="p-5">
                  <h3 className="text-sm font-semibold mb-3">Submission History</h3>
                  <div className="space-y-2.5">
                    {detail.submissions.map((s) => (
                      <div key={s.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <Badge
                              tone={
                                s.verdict === "ACCEPTED"
                                  ? "success"
                                  : s.verdict === "PENDING_COACH_REVIEW"
                                  ? "indigo"
                                  : "danger"
                              }
                            >
                              {s.verdict}
                            </Badge>
                            <span className="font-medium">{s.language.toUpperCase()}</span>
                            <span className="text-slate-500">
                              {s.passed_test_cases}/{s.total_test_cases} passed
                            </span>
                          </div>
                          <span className="text-slate-400">{new Date(s.created_at).toLocaleString()}</span>
                        </div>
                        {s.stdout_preview && (
                          <pre className="mt-2 overflow-x-auto rounded bg-slate-50 p-2 dark:bg-slate-800">
                            {s.stdout_preview}
                          </pre>
                        )}
                        {s.stderr_preview && (
                          <pre className="mt-2 overflow-x-auto rounded bg-rose-50 p-2 text-rose-800 dark:bg-rose-950/40 dark:text-rose-200">
                            {s.stderr_preview}
                          </pre>
                        )}
                        {s.coach_feedback && (
                          <p className="mt-2 text-indigo-700 dark:text-indigo-300">
                            <strong>Coach Review:</strong> {s.coach_feedback}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
