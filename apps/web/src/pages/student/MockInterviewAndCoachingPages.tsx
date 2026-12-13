import React, { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, CheckCircle2, Clock, Download, Mic, Star, Video } from "lucide-react";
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
import { useToast } from "../../hooks/useToast";
import type { QuestionItem } from "../../types";

interface MockSessionDetail {
  id: number;
  mode: string;
  interview_type: string;
  difficulty: string;
  duration_minutes: number;
  status: string;
  self_evaluation_checklist: Record<string, boolean>;
  self_notes?: string | null;
  questions: (QuestionItem & {
    mock_interview_question_id: number;
    question_order: number;
    answer?: {
      id: number;
      answer_text: string;
      time_spent_seconds: number;
      self_rating?: number | null;
      evaluation_status: string;
    } | null;
  })[];
}

export function MockInterviewWorkspacePage() {
  const { pushToast } = useToast();
  const [interviewType, setInterviewType] = useState("technical");
  const [difficulty, setDifficulty] = useState("");
  const [qCount, setQCount] = useState(5);
  const [duration, setDuration] = useState(30);
  const [activeMock, setActiveMock] = useState<MockSessionDetail | null>(null);
  const [idx, setIdx] = useState(0);
  const [answerText, setAnswerText] = useState("");
  const [selfRating, setSelfRating] = useState(4);
  const [checklist, setChecklist] = useState<Record<string, boolean>>({
    structured_explanation: false,
    edge_cases_addressed: false,
    clear_concise_delivery: false,
    star_format_used: false,
  });
  const [recording, setRecording] = useState(false);
  const [localVideoUrl, setLocalVideoUrl] = useState<string | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const { data: history, refetch: refetchHistory } = useQuery({
    queryKey: ["mock-interviews"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            id: number;
            mode: string;
            interview_type: string;
            status: string;
            question_count: number;
            started_at: string;
            overall_score?: number | null;
          }[];
        }>("/interviews")
      ).data,
  });

  const startSelfMock = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiClient.post<MockSessionDetail>("/interviews/self-practice", {
        interview_type: interviewType,
        difficulty: difficulty || null,
        question_count: qCount,
        duration_minutes: duration,
      });
      setActiveMock(res.data);
      setIdx(0);
      setAnswerText("");
      refetchHistory();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const openExisting = async (id: number) => {
    try {
      const res = await apiClient.get<MockSessionDetail>(`/interviews/${id}`);
      setActiveMock(res.data);
      setIdx(0);
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const currentQ = activeMock?.questions[idx];

  useEffect(() => {
    setAnswerText(currentQ?.answer?.answer_text || "");
    setSelfRating(currentQ?.answer?.self_rating || 4);
  }, [currentQ?.mock_interview_question_id]);

  const saveMockAnswer = async () => {
    if (!activeMock || !currentQ) return;
    try {
      await apiClient.post(`/interviews/${activeMock.id}/answers`, {
        mock_interview_question_id: currentQ.mock_interview_question_id,
        answer_text: answerText,
        time_spent_seconds: 120,
        self_rating: selfRating,
        request_coach_evaluation: false,
      });
      const updated = await apiClient.get<MockSessionDetail>(`/interviews/${activeMock.id}`);
      setActiveMock(updated.data);
      pushToast("Answer saved (self-reviewed).", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const completeMock = async () => {
    if (!activeMock) return;
    try {
      const res = await apiClient.post<MockSessionDetail>(`/interviews/${activeMock.id}/complete`, {
        self_evaluation_checklist: checklist,
      });
      setActiveMock(res.data);
      refetchHistory();
      pushToast("Mock interview completed! Reference answers unlocked.", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const toggleLocalRecording = async () => {
    if (recording) {
      mediaRecorderRef.current?.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        setLocalVideoUrl(URL.createObjectURL(blob));
      };
      mr.start();
      mediaRecorderRef.current = mr;
      setRecording(true);
    } catch {
      pushToast("Microphone permission unavailable or blocked in this browser.", "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Mock Interview Workspace"
        subtitle="Practise with deterministic question sets or review your coach-led interview sessions."
      />

      {!activeMock ? (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="p-6 lg:col-span-2">
            <h2 className="text-base font-semibold mb-4">Start Self-Practice Mock Interview</h2>
            <form onSubmit={startSelfMock} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium">Interview Type</label>
                  <select
                    value={interviewType}
                    onChange={(e) => setInterviewType(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="technical">Technical Interview</option>
                    <option value="hr">HR Interview</option>
                    <option value="behavioural">Behavioural (STAR)</option>
                    <option value="mixed">Mixed Round</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium">Difficulty</label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="">Mixed</option>
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium">Questions</label>
                  <input
                    type="number"
                    min={2}
                    max={15}
                    value={qCount}
                    onChange={(e) => setQCount(Number(e.target.value))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium">Target Duration (minutes)</label>
                  <input
                    type="number"
                    min={10}
                    max={120}
                    value={duration}
                    onChange={(e) => setDuration(Number(e.target.value))}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
              </div>
              <Button type="submit">
                <Video className="h-4 w-4" /> Start Self-Practice Session
              </Button>
            </form>
          </Card>

          <Card className="p-6">
            <h2 className="text-base font-semibold mb-3">Session History</h2>
            {!history || history.items.length === 0 ? (
              <p className="text-sm text-slate-500">No mock interviews recorded yet.</p>
            ) : (
              <div className="space-y-2">
                {history.items.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => openExisting(m.id)}
                    className="w-full rounded-lg border border-slate-200 p-3 text-left text-xs hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800"
                  >
                    <div className="flex justify-between font-semibold">
                      <span>{m.interview_type.toUpperCase()} ({m.mode.replace("_", " ")})</span>
                      <Badge tone={m.status === "completed" || m.status === "evaluated" ? "success" : "indigo"}>
                        {m.status}
                      </Badge>
                    </div>
                    <p className="mt-1 text-slate-500">
                      {m.question_count} questions · {new Date(m.started_at).toLocaleDateString()}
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
            <div className="flex items-center gap-2">
              <Button size="sm" variant="secondary" onClick={() => setActiveMock(null)}>
                Exit Session
              </Button>
              <Badge tone="indigo">{activeMock.interview_type.toUpperCase()}</Badge>
              <Badge>{activeMock.status}</Badge>
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" variant="secondary" onClick={toggleLocalRecording}>
                <Mic className="h-4 w-4" /> {recording ? "Stop Local Audio" : "Record Local Audio"}
              </Button>
              {activeMock.status === "in_progress" && (
                <Button size="sm" onClick={completeMock}>
                  Complete & Reveal Reference Answers
                </Button>
              )}
            </div>
          </div>

          {localVideoUrl && (
            <Card className="p-3 flex items-center gap-3 text-xs">
              <span>Local practice audio playback (stored only in your browser session):</span>
              <audio controls src={localVideoUrl} className="h-8" />
            </Card>
          )}

          <div className="flex flex-wrap gap-2">
            {activeMock.questions.map((q, i) => (
              <button
                key={q.mock_interview_question_id}
                type="button"
                onClick={() => setIdx(i)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold border ${
                  i === idx ? "bg-indigo-600 text-white border-indigo-600" : "bg-white dark:bg-slate-800 border-slate-300"
                }`}
              >
                Q{i + 1} {q.answer ? "✓" : ""}
              </button>
            ))}
          </div>

          {currentQ && (
            <Card className="p-6 space-y-4">
              <h2 className="text-lg font-semibold">{currentQ.title}</h2>
              <p className="text-sm text-slate-700 dark:text-slate-300">{currentQ.description}</p>
              <textarea
                rows={5}
                disabled={activeMock.status !== "in_progress"}
                value={answerText}
                onChange={(e) => setAnswerText(e.target.value)}
                placeholder="Structure your spoken/written response using clear reasoning or STAR format..."
                className="w-full rounded-lg border border-slate-300 p-3 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-sm">
                  <span>Self-Rating (1–5):</span>
                  <select
                    value={selfRating}
                    disabled={activeMock.status !== "in_progress"}
                    onChange={(e) => setSelfRating(Number(e.target.value))}
                    className="rounded border border-slate-300 px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-800"
                  >
                    {[1, 2, 3, 4, 5].map((n) => (
                      <option key={n} value={n}>
                        {n}
                      </option>
                    ))}
                  </select>
                </div>
                {activeMock.status === "in_progress" && (
                  <Button size="sm" disabled={!answerText.trim()} onClick={saveMockAnswer}>
                    Save Response
                  </Button>
                )}
              </div>

              {activeMock.status !== "in_progress" && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm space-y-1 dark:border-emerald-900 dark:bg-emerald-950/30">
                  <p className="font-semibold">Reference Explanation & Guidance</p>
                  <p>{currentQ.explanation}</p>
                  {currentQ.reference_solution && (
                    <p className="mt-1">
                      <strong>Sample Framework:</strong> {currentQ.reference_solution}
                    </p>
                  )}
                </div>
              )}
            </Card>
          )}

          {activeMock.status === "in_progress" && (
            <Card className="p-4">
              <h3 className="text-sm font-semibold mb-2">Self-Evaluation Checklist</h3>
              <div className="grid gap-2 sm:grid-cols-2 text-sm">
                {Object.entries(checklist).map(([key, checked]) => (
                  <label key={key} className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) => setChecklist((prev) => ({ ...prev, [key]: e.target.checked }))}
                    />
                    <span className="capitalize">{key.replace(/_/g, " ")}</span>
                  </label>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}

interface CoachSummary {
  user_id: number;
  full_name: string;
  designation: string;
  organization?: string | null;
  years_of_experience: number;
  expertise_areas: string[];
  average_rating: number;
  total_reviews: number;
  completed_sessions_count: number;
}

export function CoachDirectoryPage() {
  const [search, setSearch] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: ["coaches", search],
    queryFn: async () => {
      const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
      return (await apiClient.get<{ items: CoachSummary[] }>(`/coaches${qs}`)).data;
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Coach Directory"
        subtitle="Book 1-on-1 mock interviews, resume reviews, and mentoring sessions with approved coaches."
        actions={
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search coaches by name or role..."
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
        }
      />

      {isLoading ? (
        <SkeletonBlock className="h-48" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No coaches found" description="No active coaches match your search query." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {data.items.map((c) => (
            <Card key={c.user_id} className="p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-bold">{c.full_name}</h3>
                    <p className="text-xs text-slate-500">
                      {c.designation} {c.organization ? `· ${c.organization}` : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-1 text-xs font-semibold text-amber-600">
                    <Star className="h-3.5 w-3.5 fill-amber-500" /> {c.average_rating.toFixed(1)} ({c.total_reviews})
                  </div>
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  {c.years_of_experience} yr(s) experience · {c.completed_sessions_count} sessions completed
                </p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {c.expertise_areas.slice(0, 4).map((area) => (
                    <Badge key={area} tone="indigo">
                      {area}
                    </Badge>
                  ))}
                </div>
              </div>
              <Link to={`/student/coaches/${c.user_id}`}>
                <Button className="w-full" size="sm">
                  View Profile & Book Slot
                </Button>
              </Link>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function CoachDetailsBookingPage() {
  const { coachId } = useParams();
  const { pushToast } = useToast();
  const qc = useQueryClient();
  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);
  const [sessionType, setSessionType] = useState("mock_interview");
  const [topicFocus, setTopicFocus] = useState("");
  const [agenda, setAgenda] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["coach-detail", coachId],
    queryFn: async () =>
      (
        await apiClient.get<{
          coach: CoachSummary & { biography?: string; qualifications?: string };
          available_slots: { id: number; start_time: string; end_time: string; notes?: string }[];
          reviews: { id: number; student_name: string; rating: number; review_text: string; created_at: string }[];
        }>(`/coaches/${coachId}`)
      ).data,
  });

  const handleBook = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSlotId) {
      pushToast("Please choose an available time slot first.", "error");
      return;
    }
    try {
      await apiClient.post("/bookings", {
        coach_id: Number(coachId),
        availability_id: selectedSlotId,
        session_type: sessionType,
        topic_focus: topicFocus,
        agenda: agenda || null,
        meeting_mode: "online_link",
      });
      pushToast("Coaching session requested! Wait for coach confirmation.", "success");
      setSelectedSlotId(null);
      setTopicFocus("");
      setAgenda("");
      qc.invalidateQueries({ queryKey: ["coach-detail", coachId] });
      qc.invalidateQueries({ queryKey: ["my-bookings"] });
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  if (isLoading) return <SkeletonBlock className="h-80" />;
  if (!data) return <EmptyState title="Coach not found" description="Coach profile could not be loaded." />;

  return (
    <div className="space-y-6">
      <PageHeader
        title={data.coach.full_name}
        subtitle={`${data.coach.designation} · ${data.coach.years_of_experience} years experience`}
        breadcrumbs={[
          { label: "Coaches", to: "/student/coaches" },
          { label: data.coach.full_name },
        ]}
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-6 lg:col-span-2 space-y-4">
          <h2 className="text-base font-semibold">About Mentor</h2>
          <p className="text-sm text-slate-700 dark:text-slate-300">
            {data.coach.biography || "Experienced technical and career mentor."}
          </p>
          {data.coach.qualifications && (
            <p className="text-sm text-slate-600 dark:text-slate-400">
              <strong>Qualifications:</strong> {data.coach.qualifications}
            </p>
          )}
          <div className="flex flex-wrap gap-1.5">
            {data.coach.expertise_areas.map((a) => (
              <Badge key={a} tone="indigo">
                {a}
              </Badge>
            ))}
          </div>

          <div className="pt-4 border-t border-slate-200 dark:border-slate-800">
            <h3 className="text-sm font-semibold mb-3">Student Reviews ({data.reviews.length})</h3>
            {data.reviews.length === 0 ? (
              <p className="text-xs text-slate-500">No reviews submitted yet.</p>
            ) : (
              <div className="space-y-2.5">
                {data.reviews.map((r) => (
                  <div key={r.id} className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800">
                    <div className="flex justify-between font-semibold">
                      <span>{r.student_name}</span>
                      <span className="text-amber-600">{r.rating} / 5</span>
                    </div>
                    <p className="mt-1 text-slate-600 dark:text-slate-300">{r.review_text}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>

        <Card className="p-6">
          <h2 className="text-base font-semibold mb-3 flex items-center gap-2">
            <Calendar className="h-4 w-4 text-indigo-600" /> Book Available Slot
          </h2>
          {data.available_slots.length === 0 ? (
            <p className="text-sm text-slate-500">No open future slots configured by this coach.</p>
          ) : (
            <form onSubmit={handleBook} className="space-y-4">
              <div className="max-h-48 overflow-y-auto space-y-2">
                {data.available_slots.map((slot) => (
                  <button
                    key={slot.id}
                    type="button"
                    onClick={() => setSelectedSlotId(slot.id)}
                    className={`w-full rounded-lg border p-2.5 text-left text-xs ${
                      selectedSlotId === slot.id
                        ? "border-indigo-600 bg-indigo-50 dark:bg-indigo-950/40"
                        : "border-slate-200 dark:border-slate-700"
                    }`}
                  >
                    <p className="font-semibold">{new Date(slot.start_time).toLocaleString()}</p>
                    <p className="text-slate-500">Until {new Date(slot.end_time).toLocaleTimeString()}</p>
                  </button>
                ))}
              </div>
              <div>
                <label className="block text-xs font-medium">Session Type</label>
                <select
                  value={sessionType}
                  onChange={(e) => setSessionType(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="mock_interview">Mock Interview</option>
                  <option value="resume_review">Resume Review</option>
                  <option value="technical_mentoring">Technical Mentoring</option>
                  <option value="career_guidance">Career Guidance</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium">Topic Focus</label>
                <input
                  required
                  value={topicFocus}
                  onChange={(e) => setTopicFocus(e.target.value)}
                  placeholder="e.g. Trees, Graphs & System Design"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs font-medium">Agenda / Notes (optional)</label>
                <textarea
                  rows={2}
                  value={agenda}
                  onChange={(e) => setAgenda(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
              <Button type="submit" className="w-full" disabled={!selectedSlotId}>
                Request Booking
              </Button>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}

export function StudentCoachingHistoryPage() {
  const { pushToast } = useToast();
  const qc = useQueryClient();
  const [reviewBookingId, setReviewBookingId] = useState<number | null>(null);
  const [rating, setRating] = useState(5);
  const [reviewText, setReviewText] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["my-bookings"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            id: number;
            coach_name: string;
            session_type: string;
            topic_focus: string;
            status: string;
            scheduled_start: string;
            meeting_link?: string | null;
            has_review: boolean;
          }[];
        }>("/bookings")
      ).data,
  });

  const cancelBooking = async (id: number) => {
    try {
      await apiClient.patch(`/bookings/${id}/status`, {
        status: "cancelled",
        cancellation_reason: "Cancelled by student",
      });
      pushToast("Booking cancelled.", "info");
      qc.invalidateQueries({ queryKey: ["my-bookings"] });
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const submitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewBookingId) return;
    try {
      await apiClient.post(`/bookings/${reviewBookingId}/review`, {
        rating,
        review_text: reviewText,
      });
      pushToast("Thank you! Your review has been published.", "success");
      setReviewBookingId(null);
      setReviewText("");
      qc.invalidateQueries({ queryKey: ["my-bookings"] });
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Coaching Sessions & History"
        subtitle="Manage requested, confirmed, and completed mentoring sessions."
        actions={
          <Link to="/student/coaches">
            <Button>Find a Coach</Button>
          </Link>
        }
      />

      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No coaching sessions yet" description="Book a session from the Coach Directory to get started." />
      ) : (
        <div className="space-y-3">
          {data.items.map((b) => (
            <Card key={b.id} className="p-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <Badge tone={b.status === "completed" ? "success" : b.status === "cancelled" || b.status === "rejected" ? "danger" : "indigo"}>
                    {b.status}
                  </Badge>
                  <span className="text-xs uppercase text-slate-500">{b.session_type.replace("_", " ")}</span>
                </div>
                <h3 className="mt-1 font-semibold">{b.topic_focus}</h3>
                <p className="text-xs text-slate-500">
                  Coach: {b.coach_name} · {new Date(b.scheduled_start).toLocaleString()}
                </p>
                {b.meeting_link && b.status === "confirmed" && (
                  <a href={b.meeting_link} target="_blank" rel="noreferrer" className="text-xs text-indigo-600 underline mt-1 inline-block">
                    Join Meeting Link
                  </a>
                )}
              </div>
              <div className="flex gap-2">
                {["requested", "confirmed", "rescheduled"].includes(b.status) && (
                  <Button size="sm" variant="secondary" onClick={() => cancelBooking(b.id)}>
                    Cancel
                  </Button>
                )}
                {b.status === "completed" && !b.has_review && (
                  <Button size="sm" onClick={() => setReviewBookingId(b.id)}>
                    Leave Review
                  </Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}

      {reviewBookingId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
          <Card className="w-full max-w-md p-6">
            <h3 className="text-lg font-semibold">Rate Coaching Session</h3>
            <form onSubmit={submitReview} className="mt-4 space-y-3">
              <div>
                <label className="block text-sm font-medium">Rating (1–5)</label>
                <select
                  value={rating}
                  onChange={(e) => setRating(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                >
                  {[5, 4, 3, 2, 1].map((n) => (
                    <option key={n} value={n}>
                      {n} Star(s)
                    </option>
                  ))}
                </select>
              </div>
              <textarea
                required
                rows={3}
                value={reviewText}
                onChange={(e) => setReviewText(e.target.value)}
                placeholder="Share constructive feedback about your session..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
              <div className="flex justify-end gap-2">
                <Button type="button" variant="secondary" onClick={() => setReviewBookingId(null)}>
                  Cancel
                </Button>
                <Button type="submit">Submit Review</Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}

export function StudentFeedbackPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["student-evaluations"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            id: number;
            coach_name: string;
            overall_score: number;
            readiness_recommendation: string;
            strengths: string;
            weaknesses: string;
            detailed_feedback: string;
            suggested_improvements: string;
            recommended_topics: string[];
            created_at: string;
            criterion_scores: { criterion_name: string; score: number; max_score: number; comment?: string }[];
          }[];
        }>("/evaluations")
      ).data,
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Feedback & Evaluations"
        subtitle="Structured rubric evaluations submitted by your coaches."
      />
      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No coach evaluations yet" description="Completed coach-led mock interviews and evaluations will appear here." />
      ) : (
        <div className="space-y-4">
          {data.items.map((ev) => (
            <Card key={ev.id} className="p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Badge tone="indigo">Score: {ev.overall_score}%</Badge>
                    <Badge tone="success">{ev.readiness_recommendation.replace(/_/g, " ")}</Badge>
                  </div>
                  <p className="mt-1 text-sm text-slate-500">
                    Evaluated by <strong>{ev.coach_name}</strong> on {new Date(ev.created_at).toLocaleDateString()}
                  </p>
                </div>
                <a
                  href={`/api/v1/reports/evaluations/${ev.id}.pdf`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 dark:border-slate-700"
                >
                  <Download className="h-3.5 w-3.5" /> Download Evaluation PDF
                </a>
              </div>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {ev.criterion_scores.map((cs) => (
                  <div key={cs.criterion_name} className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800">
                    <p className="font-semibold">{cs.criterion_name}</p>
                    <p className="mt-1 text-base font-bold text-indigo-600">
                      {cs.score} / {cs.max_score}
                    </p>
                    {cs.comment && <p className="mt-1 text-slate-500">{cs.comment}</p>}
                  </div>
                ))}
              </div>

              <div className="grid gap-4 sm:grid-cols-2 text-sm">
                <div>
                  <p className="font-semibold">Strengths</p>
                  <p className="text-slate-600 dark:text-slate-300 mt-1">{ev.strengths}</p>
                </div>
                <div>
                  <p className="font-semibold">Areas to Improve</p>
                  <p className="text-slate-600 dark:text-slate-300 mt-1">{ev.weaknesses}</p>
                </div>
              </div>
              <div className="text-sm">
                <p className="font-semibold">Detailed Feedback & Next Steps</p>
                <p className="text-slate-600 dark:text-slate-300 mt-1">{ev.detailed_feedback}</p>
                <p className="text-slate-600 dark:text-slate-300 mt-1">
                  <strong>Action Plan:</strong> {ev.suggested_improvements}
                </p>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
