import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, CheckCircle2, ClipboardCheck, Download, FileText, Star, Users } from "lucide-react";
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

export function CoachDashboardPage() {
  const { data: bookings } = useQuery({
    queryKey: ["coach-bookings"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; student_name: string; topic_focus: string; status: string; scheduled_start: string }[] }>("/bookings")).data,
  });

  const { data: profile } = useQuery({
    queryKey: ["coach-my-profile"],
    queryFn: async () =>
      (await apiClient.get<{ average_rating: number; total_reviews: number; completed_sessions_count: number }>("/coaches/me/profile")).data,
  });

  const { data: resumes } = useQuery({
    queryKey: ["coach-resume-queue"],
    queryFn: async () => (await apiClient.get<{ items: { id: number; status: string }[] }>("/resumes/reviews/queue")).data,
  });

  const items = bookings?.items || [];
  const requested = items.filter((b) => b.status === "requested").length;
  const upcoming = items.filter((b) => ["confirmed", "rescheduled", "in_progress"].includes(b.status)).length;
  const pendingResumes = (resumes?.items || []).filter((r) => r.status !== "completed").length;

  return (
    <div className="space-y-6">
      <PageHeader title="Coach Dashboard" subtitle="Manage mentoring requests, structured evaluations, and student progress." />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Pending Requests" value={requested} icon={<Calendar className="h-5 w-5" />} />
        <StatCard label="Upcoming Sessions" value={upcoming} icon={<Users className="h-5 w-5" />} />
        <StatCard label="Completed Sessions" value={profile?.completed_sessions_count ?? 0} icon={<CheckCircle2 className="h-5 w-5" />} />
        <StatCard
          label="Average Rating"
          value={profile ? `${profile.average_rating.toFixed(1)} / 5` : "-"}
          subtext={`${profile?.total_reviews ?? 0} review(s) · ${pendingResumes} pending resume(s)`}
          icon={<Star className="h-5 w-5" />}
        />
      </div>

      <Card className="p-5">
        <h2 className="text-base font-semibold mb-3">Recent Coaching Bookings</h2>
        {items.length === 0 ? (
          <p className="text-sm text-slate-500">No coaching sessions scheduled yet.</p>
        ) : (
          <div className="space-y-2">
            {items.slice(0, 8).map((b) => (
              <div key={b.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800">
                <div>
                  <p className="font-medium">{b.topic_focus}</p>
                  <p className="text-xs text-slate-500">
                    Student: {b.student_name} · {new Date(b.scheduled_start).toLocaleString()}
                  </p>
                </div>
                <Badge tone={b.status === "completed" ? "success" : "indigo"}>{b.status}</Badge>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

export function CoachProfilePage() {
  const { pushToast } = useToast();
  const { data, isLoading } = useQuery({
    queryKey: ["coach-my-profile"],
    queryFn: async () =>
      (
        await apiClient.get<{
          full_name: string;
          designation: string;
          organization?: string;
          years_of_experience: number;
          expertise_areas: string[];
          qualifications?: string;
          biography?: string;
          meeting_link_default?: string;
          is_accepting_bookings: boolean;
        }>("/coaches/me/profile")
      ).data,
  });

  const [fullName, setFullName] = useState("");
  const [designation, setDesignation] = useState("");
  const [org, setOrg] = useState("");
  const [exp, setExp] = useState(1);
  const [expertiseText, setExpertiseText] = useState("");
  const [qualifications, setQualifications] = useState("");
  const [biography, setBiography] = useState("");
  const [meetingLink, setMeetingLink] = useState("");
  const [accepting, setAccepting] = useState(true);

  useEffect(() => {
    if (!data) return;
    setFullName(data.full_name || "");
    setDesignation(data.designation || "");
    setOrg(data.organization || "");
    setExp(data.years_of_experience || 0);
    setExpertiseText((data.expertise_areas || []).join(", "));
    setQualifications(data.qualifications || "");
    setBiography(data.biography || "");
    setMeetingLink(data.meeting_link_default || "");
    setAccepting(data.is_accepting_bookings);
  }, [data]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.put("/coaches/me/profile", {
        full_name: fullName,
        designation,
        organization: org || null,
        years_of_experience: exp,
        expertise_areas: expertiseText.split(",").map((s) => s.trim()).filter(Boolean),
        qualifications: qualifications || null,
        biography: biography || null,
        meeting_link_default: meetingLink || null,
        is_accepting_bookings: accepting,
      });
      pushToast("Coach profile updated.", "success");
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  if (isLoading) return <SkeletonBlock />;

  return (
    <div className="space-y-6 max-w-2xl">
      <PageHeader title="Coach Professional Profile" subtitle="Keep your expertise, credentials, and booking status up to date." />
      <Card className="p-6">
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium">Full Name</label>
              <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-sm font-medium">Designation</label>
              <input required value={designation} onChange={(e) => setDesignation(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-sm font-medium">Organization</label>
              <input value={org} onChange={(e) => setOrg(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <div>
              <label className="block text-sm font-medium">Years of Experience</label>
              <input type="number" min={0} max={60} value={exp} onChange={(e) => setExp(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium">Expertise Areas (comma-separated)</label>
            <input value={expertiseText} onChange={(e) => setExpertiseText(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div>
            <label className="block text-sm font-medium">Default Online Meeting Link (optional)</label>
            <input value={meetingLink} onChange={(e) => setMeetingLink(e.target.value)} placeholder="https://meet.example.com/your-room" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div>
            <label className="block text-sm font-medium">Qualifications</label>
            <textarea rows={2} value={qualifications} onChange={(e) => setQualifications(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div>
            <label className="block text-sm font-medium">Biography</label>
            <textarea rows={3} value={biography} onChange={(e) => setBiography(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={accepting} onChange={(e) => setAccepting(e.target.checked)} />
            <span>Accepting new student bookings</span>
          </label>
          <Button type="submit">Save Coach Profile</Button>
        </form>
      </Card>
    </div>
  );
}

export function CoachAvailabilityPage() {
  const { pushToast } = useToast();
  const [dateStr, setDateStr] = useState(() => new Date(Date.now() + 86400000).toISOString().split("T")[0]);
  const [startHour, setStartHour] = useState("10:00");
  const [endHour, setEndHour] = useState("11:00");
  const [notes, setNotes] = useState("");

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["coach-availability"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; start_time: string; end_time: string; is_booked: boolean; notes?: string }[] }>("/bookings/availability?include_booked=true")).data,
  });

  const addSlot = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const startIso = new Date(`${dateStr}T${startHour}:00`).toISOString();
      const endIso = new Date(`${dateStr}T${endHour}:00`).toISOString();
      await apiClient.post("/bookings/availability", {
        start_time: startIso,
        end_time: endIso,
        notes: notes || null,
      });
      pushToast("Availability slot added.", "success");
      setNotes("");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const removeSlot = async (id: number) => {
    try {
      await apiClient.delete(`/bookings/availability/${id}`);
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Availability Calendar" subtitle="Publish open time slots for student mock interviews and mentoring." />
      <Card className="p-6">
        <form onSubmit={addSlot} className="grid gap-3 sm:grid-cols-5 items-end">
          <div>
            <label className="block text-xs font-medium">Date</label>
            <input type="date" required value={dateStr} onChange={(e) => setDateStr(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div>
            <label className="block text-xs font-medium">Start Time</label>
            <input type="time" required value={startHour} onChange={(e) => setStartHour(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div>
            <label className="block text-xs font-medium">End Time</label>
            <input type="time" required value={endHour} onChange={(e) => setEndHour(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <div>
            <label className="block text-xs font-medium">Notes (optional)</label>
            <input value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="DSA / System Design" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          </div>
          <Button type="submit">Add Slot</Button>
        </form>
      </Card>

      {isLoading ? (
        <SkeletonBlock />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data?.items.map((s) => (
            <Card key={s.id} className="p-4 flex items-center justify-between">
              <div>
                <p className="text-sm font-semibold">{new Date(s.start_time).toLocaleString()}</p>
                <p className="text-xs text-slate-500">Until {new Date(s.end_time).toLocaleTimeString()}</p>
                {s.notes && <p className="text-xs text-indigo-600 mt-1">{s.notes}</p>}
              </div>
              {s.is_booked ? (
                <Badge tone="indigo">Booked</Badge>
              ) : (
                <Button size="sm" variant="secondary" onClick={() => removeSlot(s.id)}>
                  Remove
                </Button>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function CoachBookingsPage({ onlyRequests = false }: { onlyRequests?: boolean }) {
  const { pushToast } = useToast();
  const qc = useQueryClient();
  const [meetingLinks, setMeetingLinks] = useState<Record<number, string>>({});

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["coach-bookings", onlyRequests],
    queryFn: async () => {
      const qs = onlyRequests ? "?status=requested" : "";
      return (
        await apiClient.get<{
          items: {
            id: number;
            student_id: number;
            student_name: string;
            session_type: string;
            topic_focus: string;
            agenda?: string | null;
            status: string;
            scheduled_start: string;
            meeting_link?: string | null;
          }[];
        }>(`/bookings${qs}`)
      ).data;
    },
  });

  const transition = async (id: number, status: string) => {
    try {
      await apiClient.patch(`/bookings/${id}/status`, {
        status,
        meeting_link: meetingLinks[id] || undefined,
      });
      pushToast(`Session marked ${status}.`, "success");
      await refetch();
      qc.invalidateQueries({ queryKey: ["coach-bookings"] });
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={onlyRequests ? "Pending Booking Requests" : "Coaching Sessions & History"}
        subtitle="Confirm, start, complete, or manage student coaching appointments."
      />
      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No sessions found" description="No bookings match this view." />
      ) : (
        <div className="space-y-3">
          {data.items.map((b) => (
            <Card key={b.id} className="p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <Badge tone="indigo">{b.status}</Badge>
                    <span className="text-xs text-slate-500">{b.session_type.replace("_", " ")}</span>
                  </div>
                  <h3 className="mt-1 font-semibold">{b.topic_focus}</h3>
                  <p className="text-xs text-slate-500">
                    Student: <strong>{b.student_name}</strong> · {new Date(b.scheduled_start).toLocaleString()}
                  </p>
                  {b.agenda && <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">Agenda: {b.agenda}</p>}
                </div>
                <div className="flex flex-wrap gap-2">
                  {b.status === "requested" && (
                    <>
                      <Button size="sm" onClick={() => transition(b.id, "confirmed")}>Confirm</Button>
                      <Button size="sm" variant="danger" onClick={() => transition(b.id, "rejected")}>Reject</Button>
                    </>
                  )}
                  {b.status === "confirmed" && (
                    <>
                      <Button size="sm" variant="secondary" onClick={() => transition(b.id, "in_progress")}>Start Session</Button>
                      <Button size="sm" onClick={() => transition(b.id, "completed")}>Mark Completed</Button>
                      <Button size="sm" variant="ghost" onClick={() => transition(b.id, "no_show")}>No-Show</Button>
                    </>
                  )}
                  {b.status === "in_progress" && (
                    <Button size="sm" onClick={() => transition(b.id, "completed")}>Complete Session</Button>
                  )}
                </div>
              </div>
              {b.status === "requested" && (
                <input
                  value={meetingLinks[b.id] || b.meeting_link || ""}
                  onChange={(e) => setMeetingLinks((p) => ({ ...p, [b.id]: e.target.value }))}
                  placeholder="Optional meeting URL to share upon confirmation..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                />
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function CoachStudentsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["coach-students"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            student_id: number;
            full_name: string;
            email: string;
            college_name?: string;
            total_bookings: number;
            completed_sessions: number;
            questions_attempted: number;
            average_assessment_percentage: number | null;
          }[];
        }>("/coaches/me/students")
      ).data,
  });

  return (
    <div className="space-y-6">
      <PageHeader title="Assigned Students" subtitle="Track preparation progress of students who have booked sessions with you." />
      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState title="No assigned students yet" description="Students appear here once they book a coaching session with you." />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.items.map((s) => (
            <Card key={s.student_id} className="p-5 space-y-2">
              <div className="flex justify-between">
                <div>
                  <h3 className="font-bold">{s.full_name}</h3>
                  <p className="text-xs text-slate-500">{s.email} {s.college_name ? `· ${s.college_name}` : ""}</p>
                </div>
                <Badge tone="indigo">{s.completed_sessions}/{s.total_bookings} sessions</Badge>
              </div>
              <div className="grid grid-cols-2 gap-2 pt-2 text-xs">
                <div className="rounded bg-slate-50 p-2 dark:bg-slate-800">
                  <span className="text-slate-500">Questions Practised:</span> <strong>{s.questions_attempted}</strong>
                </div>
                <div className="rounded bg-slate-50 p-2 dark:bg-slate-800">
                  <span className="text-slate-500">Avg Assessment:</span>{" "}
                  <strong>{s.average_assessment_percentage !== null ? `${s.average_assessment_percentage}%` : "-"}</strong>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function CoachEvaluationsPage() {
  const { pushToast } = useToast();
  const [bookingId, setBookingId] = useState("");
  const [studentId, setStudentId] = useState("");
  const [scores, setScores] = useState<Record<number, number>>({});
  const [strengths, setStrengths] = useState("");
  const [weaknesses, setWeaknesses] = useState("");
  const [detailedFeedback, setDetailedFeedback] = useState("");
  const [improvements, setImprovements] = useState("");
  const [readiness, setReadiness] = useState("almost_ready");

  const { data: criteria } = useQuery({
    queryKey: ["eval-criteria"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; name: string; weight_percentage: number; max_score: number }[] }>("/evaluations/criteria")).data,
  });

  const { data: bookings } = useQuery({
    queryKey: ["coach-bookings-eval"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; student_id: number; student_name: string; topic_focus: string; status: string }[] }>("/bookings")).data,
  });

  const { data: evals, refetch } = useQuery({
    queryKey: ["coach-evaluations"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; student_name: string; overall_score: number; readiness_recommendation: string; created_at: string }[] }>("/evaluations")).data,
  });

  useEffect(() => {
    if (!criteria?.items) return;
    setScores((prev) => {
      const next = { ...prev };
      for (const c of criteria.items) {
        if (next[c.id] === undefined) next[c.id] = 7;
      }
      return next;
    });
  }, [criteria]);

  const handleBookingPick = (bId: string) => {
    setBookingId(bId);
    const match = bookings?.items.find((b) => String(b.id) === bId);
    if (match) setStudentId(String(match.student_id));
  };

  const submitEvaluation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!criteria?.items || !studentId) {
      pushToast("Select a student or booking first.", "error");
      return;
    }
    try {
      await apiClient.post("/evaluations", {
        student_id: Number(studentId),
        booking_id: bookingId ? Number(bookingId) : null,
        criterion_scores: criteria.items.map((c) => ({
          criterion_id: c.id,
          score: scores[c.id] ?? 7,
        })),
        strengths,
        weaknesses,
        detailed_feedback: detailedFeedback,
        suggested_improvements: improvements,
        readiness_recommendation: readiness,
      });
      pushToast("Structured interview evaluation published!", "success");
      setStrengths("");
      setWeaknesses("");
      setDetailedFeedback("");
      setImprovements("");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Interview Evaluations & Feedback" subtitle="Evaluate student interviews using weighted rubric criteria." />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-6 lg:col-span-2">
          <h2 className="text-base font-semibold mb-4 flex items-center gap-2">
            <ClipboardCheck className="h-4 w-4 text-indigo-600" /> Submit Structured Evaluation
          </h2>
          <form onSubmit={submitEvaluation} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium">Select Coaching Session</label>
                <select
                  value={bookingId}
                  onChange={(e) => handleBookingPick(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="">Choose Booking...</option>
                  {bookings?.items.map((b) => (
                    <option key={b.id} value={b.id}>
                      #{b.id} · {b.student_name} — {b.topic_focus} ({b.status})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium">Readiness Recommendation</label>
                <select
                  value={readiness}
                  onChange={(e) => setReadiness(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                >
                  <option value="interview_ready">Interview Ready</option>
                  <option value="almost_ready">Almost Ready</option>
                  <option value="developing">Developing</option>
                  <option value="needs_foundation">Needs Foundation</option>
                </select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {criteria?.items.map((c) => (
                <div key={c.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                  <div className="flex justify-between font-medium mb-1">
                    <span>{c.name} ({c.weight_percentage}%)</span>
                    <span>{scores[c.id] ?? 7} / {c.max_score}</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={c.max_score}
                    step={0.5}
                    value={scores[c.id] ?? 7}
                    onChange={(e) => setScores((p) => ({ ...p, [c.id]: Number(e.target.value) }))}
                    className="w-full"
                  />
                </div>
              ))}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <textarea required rows={2} value={strengths} onChange={(e) => setStrengths(e.target.value)} placeholder="Observed strengths..." className="rounded-lg border border-slate-300 p-2.5 text-sm dark:border-slate-700 dark:bg-slate-800" />
              <textarea required rows={2} value={weaknesses} onChange={(e) => setWeaknesses(e.target.value)} placeholder="Observed weaknesses..." className="rounded-lg border border-slate-300 p-2.5 text-sm dark:border-slate-700 dark:bg-slate-800" />
            </div>
            <textarea required rows={3} value={detailedFeedback} onChange={(e) => setDetailedFeedback(e.target.value)} placeholder="Detailed written feedback..." className="w-full rounded-lg border border-slate-300 p-2.5 text-sm dark:border-slate-700 dark:bg-slate-800" />
            <textarea required rows={2} value={improvements} onChange={(e) => setImprovements(e.target.value)} placeholder="Suggested concrete improvements..." className="w-full rounded-lg border border-slate-300 p-2.5 text-sm dark:border-slate-700 dark:bg-slate-800" />
            <Button type="submit">Publish Evaluation</Button>
          </form>
        </Card>

        <Card className="p-6">
          <h2 className="text-base font-semibold mb-3">Submitted Evaluations</h2>
          <div className="space-y-2.5">
            {evals?.items.map((ev) => (
              <div key={ev.id} className="rounded-lg border border-slate-200 p-3 text-xs space-y-1 dark:border-slate-800">
                <div className="flex justify-between font-semibold">
                  <span>{ev.student_name}</span>
                  <Badge tone="indigo">{ev.overall_score}%</Badge>
                </div>
                <p className="text-slate-500">{ev.readiness_recommendation.replace(/_/g, " ")}</p>
                <a href={`/api/v1/reports/evaluations/${ev.id}.pdf`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-indigo-600 underline">
                  <Download className="h-3 w-3" /> Export PDF
                </a>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

export function CoachResumeReviewsPage() {
  const { pushToast } = useToast();
  const [comments, setComments] = useState<Record<number, string>>({});
  const [formattingNotes, setFormattingNotes] = useState<Record<number, string>>({});
  const [projectsNotes, setProjectsNotes] = useState<Record<number, string>>({});

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["coach-resume-queue"],
    queryFn: async () =>
      (
        await apiClient.get<{
          items: {
            id: number;
            resume_id: number;
            resume_label: string;
            original_filename: string;
            student_name: string;
            student_notes?: string | null;
            status: string;
            overall_comments?: string | null;
          }[];
        }>("/resumes/reviews/queue")
      ).data,
  });

  const completeReview = async (reviewId: number) => {
    try {
      await apiClient.post(`/resumes/reviews/${reviewId}/complete`, {
        status: "completed",
        overall_comments: comments[reviewId] || "Reviewed resume structure and technical highlights.",
        section_feedback: {
          projects: projectsNotes[reviewId] || "Quantify impact and tech stack.",
          formatting: formattingNotes[reviewId] || "Keep layout clean and 1 page.",
        },
      });
      pushToast("Resume review completed and sent to student.", "success");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Resume Review Queue" subtitle="Download student resumes and provide section-by-section feedback." />
      {isLoading ? (
        <SkeletonBlock />
      ) : !data || data.items.length === 0 ? (
        <EmptyState icon={<FileText className="h-5 w-5" />} title="No resume reviews pending" description="Student resume review requests appear here." />
      ) : (
        <div className="space-y-4">
          {data.items.map((r) => (
            <Card key={r.id} className="p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-semibold">{r.student_name} — {r.resume_label}</h3>
                    <Badge tone={r.status === "completed" ? "success" : "indigo"}>{r.status}</Badge>
                  </div>
                  {r.student_notes && <p className="text-xs text-slate-500 mt-1">Student note: {r.student_notes}</p>}
                </div>
                <a
                  href={`/api/v1/resumes/${r.resume_id}/download`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700"
                >
                  <Download className="h-3.5 w-3.5" /> Download ({r.original_filename})
                </a>
              </div>

              {r.status !== "completed" ? (
                <div className="space-y-2">
                  <div className="grid gap-2 sm:grid-cols-2">
                    <input value={projectsNotes[r.id] || ""} onChange={(e) => setProjectsNotes((p) => ({ ...p, [r.id]: e.target.value }))} placeholder="Projects section feedback..." className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800" />
                    <input value={formattingNotes[r.id] || ""} onChange={(e) => setFormattingNotes((p) => ({ ...p, [r.id]: e.target.value }))} placeholder="Formatting & clarity feedback..." className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800" />
                  </div>
                  <div className="flex gap-2">
                    <input value={comments[r.id] || ""} onChange={(e) => setComments((p) => ({ ...p, [r.id]: e.target.value }))} placeholder="Overall review summary (min 10 chars)..." className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800" />
                    <Button size="sm" onClick={() => completeReview(r.id)}>Submit Review</Button>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-slate-600 dark:text-slate-300"><strong>Submitted Feedback:</strong> {r.overall_comments}</p>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export function CoachAssignmentsPage() {
  const { pushToast } = useToast();
  const [studentId, setStudentId] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [reviewNotes, setReviewNotes] = useState<Record<number, string>>({});

  const { data: students } = useQuery({
    queryKey: ["coach-students"],
    queryFn: async () => (await apiClient.get<{ items: { student_id: number; full_name: string }[] }>("/coaches/me/students")).data,
  });

  const { data: assignments, refetch } = useQuery({
    queryKey: ["coach-assignments"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; student_name: string; title: string; description: string; status: string; submissions: { submission_notes: string }[] }[] }>("/planner/assignments")).data,
  });

  const { data: codeQueue, refetch: refetchCode } = useQuery({
    queryKey: ["pending-code-reviews"],
    queryFn: async () =>
      (await apiClient.get<{ items: { id: number; problem_title: string; student_name: string; language: string; source_code: string }[] }>("/coding/submissions/pending-review")).data,
  });

  const createAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiClient.post("/planner/assignments", {
        student_id: Number(studentId),
        title,
        description,
        priority: "high",
      });
      setTitle("");
      setDescription("");
      pushToast("Assignment sent to student.", "success");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const reviewAssignment = async (id: number) => {
    try {
      await apiClient.post(`/planner/assignments/${id}/review`, {
        coach_review_notes: reviewNotes[id] || "Reviewed and approved.",
        mark_completed: true,
      });
      pushToast("Assignment marked completed.", "success");
      await refetch();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  const reviewCode = async (subId: number) => {
    try {
      await apiClient.post(`/coding/submissions/${subId}/review`, {
        verdict: "COACH_REVIEWED",
        coach_feedback: reviewNotes[subId] || "Clean approach; consider edge cases for empty inputs.",
      });
      pushToast("Code submission reviewed.", "success");
      await refetchCode();
    } catch (err) {
      pushToast(getErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Assignments & Code Reviews" subtitle="Assign targeted follow-up exercises and review student submissions." />

      <Card className="p-6">
        <h2 className="text-base font-semibold mb-4">Assign New Task</h2>
        <form onSubmit={createAssignment} className="grid gap-3 sm:grid-cols-4 items-end">
          <select required value={studentId} onChange={(e) => setStudentId(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
            <option value="">Select Student...</option>
            {students?.items.map((s) => (
              <option key={s.student_id} value={s.student_id}>{s.full_name}</option>
            ))}
          </select>
          <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Task title..." className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <input required value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Instructions..." className="rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
          <Button type="submit">Assign Task</Button>
        </form>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold">Student Assignments</h2>
          {assignments?.items.map((a) => (
            <div key={a.id} className="rounded-lg border border-slate-200 p-3 text-xs space-y-2 dark:border-slate-800">
              <div className="flex justify-between font-semibold">
                <span>{a.title} ({a.student_name})</span>
                <Badge tone="indigo">{a.status}</Badge>
              </div>
              {a.submissions[0] && <p className="text-slate-600 dark:text-slate-300">Submission: {a.submissions[0].submission_notes}</p>}
              {a.status === "submitted" && (
                <div className="flex gap-2">
                  <input value={reviewNotes[a.id] || ""} onChange={(e) => setReviewNotes((p) => ({ ...p, [a.id]: e.target.value }))} placeholder="Review notes..." className="flex-1 rounded border border-slate-300 px-2 py-1 dark:border-slate-700 dark:bg-slate-800" />
                  <Button size="sm" onClick={() => reviewAssignment(a.id)}>Approve</Button>
                </div>
              )}
            </div>
          ))}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold">Pending Code Reviews</h2>
          {!codeQueue || codeQueue.items.length === 0 ? (
            <p className="text-xs text-slate-500">No coding submissions awaiting review.</p>
          ) : (
            codeQueue.items.map((c) => (
              <div key={c.id} className="rounded-lg border border-slate-200 p-3 text-xs space-y-2 dark:border-slate-800">
                <p className="font-semibold">{c.problem_title} — {c.student_name} ({c.language.toUpperCase()})</p>
                <pre className="max-h-32 overflow-auto rounded bg-slate-900 p-2 text-slate-100">{c.source_code}</pre>
                <div className="flex gap-2">
                  <input value={reviewNotes[c.id] || ""} onChange={(e) => setReviewNotes((p) => ({ ...p, [c.id]: e.target.value }))} placeholder="Code review feedback..." className="flex-1 rounded border border-slate-300 px-2 py-1 dark:border-slate-700 dark:bg-slate-800" />
                  <Button size="sm" onClick={() => reviewCode(c.id)}>Submit Review</Button>
                </div>
              </div>
            ))
          )}
        </Card>
      </div>
    </div>
  );
}
