# User Manuals & Known Limitations

## Student Manual
1. Register at `/register` and set your target job role, target company, and daily study capacity under **Profile**.
2. Use **Question Bank** and **Practice** to drill Technical, Aptitude, and HR questions with instant explanations after submission. Missed questions automatically enter your **Revision Queue**.
3. Take timed tests under **Assessments** (supports auto-save, mark for review, refresh resume, and PDF report export).
4. Solve SQL exercises live in **Coding & SQL**. If Docker is unavailable on your host, submit C/C++/Java/Python code for manual coach review.
5. Schedule 1-on-1 mentoring via **Coaches**, track recommendations in **Study Planner**, and upload PDF/DOCX resumes in **Resumes**.

## Coach Manual
1. Apply at `/coach-apply` and wait for administrator approval.
2. Publish open time slots in **Availability** and confirm or reject incoming student sessions in **Booking Requests**.
3. Complete sessions in **Sessions & History**, then submit weighted criterion scores and detailed written feedback in **Evaluations**.
4. Review uploaded resumes in **Resume Reviews** and assign follow-up exercises in **Assignments**.

## Administrator Manual
1. Create the initial administrator via CLI (`.\scripts\create-admin.ps1`) using `.env` or interactive prompt.
2. Approve pending coaches in **Coach Approvals**, manage users in **Users**, and monitor **Audit Logs**.
3. Create or bulk-import questions via CSV/JSON in **Question Bank**, publish timed tests in **Assessments**, and configure thresholds in **System Settings**.

## Known Limitations
- **Automated Coding Execution**: Requires Docker Desktop running locally (`docker info`). When Docker is absent, automated C/C++/Java/Python execution is explicitly disabled (`EXECUTION_UNAVAILABLE`) and students use the built-in **Submit for Coach Review** workflow. SQL exercises run natively in an isolated in-memory SQLite sandbox without Docker.
- **Local Email Testing**: Password reset emails require optional Mailpit (`docker compose up -d mailpit`) and `SMTP_ENABLED=true`. Reset tokens are never exposed in public HTTP responses.
- **Video Conferencing**: Coaching sessions support in-person details or manually pasted meeting links; built-in WebRTC video calling is intentionally not claimed.
