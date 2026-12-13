"""52 validated HR & Behavioural interview questions across 12 HR topics."""

def _hq_mcq(topic_slug: str, title: str, desc: str, opts: list[tuple[str, bool]], exp: str, diff: str = "easy"):
    return {
        "category_slug": "hr-and-behavioural-preparation",
        "topic_slug": topic_slug,
        "title": title,
        "description": desc,
        "question_type": "mcq",
        "difficulty": diff,
        "options": [
            {"option_key": chr(65 + i), "option_text": text, "is_correct": ok, "option_order": i}
            for i, (text, ok) in enumerate(opts)
        ],
        "explanation": exp,
        "job_role_tags": ["Software Engineer", "Graduate Engineer Trainee", "Technical Support Engineer"],
    }


def _hq_beh(topic_slug: str, title: str, desc: str, exp: str, ref: str, diff: str = "medium"):
    return {
        "category_slug": "hr-and-behavioural-preparation",
        "topic_slug": topic_slug,
        "title": title,
        "description": desc,
        "question_type": "behavioural",
        "difficulty": diff,
        "options": [],
        "explanation": exp,
        "reference_solution": ref,
        "job_role_tags": ["Software Engineer", "Full Stack Developer", "Data Analyst"],
    }


HR_QUESTIONS = [
    # Self-introduction (5)
    _hq_mcq("self-introduction", "Effective 60-Second Introduction", "What is the strongest structure for answering 'Tell me about yourself' in a placement interview?", [("Reciting your childhood biography chronologically", False), ("Present background & core strengths -> Relevant projects/experience -> Why this role", True), ("Listing every hobby and movie you enjoy", False), ("Reading your entire resume line-by-line", False)], "Present-Past-Future keeps the pitch crisp (60-90 seconds) and directly connects your skills to the role."),
    _hq_beh("self-introduction", "Tell Me About Yourself (Fresher)", "Introduce yourself in 60–90 seconds highlighting your academic foundation, one impactful project, and role alignment.", "A strong introduction balances technical credibility with concise communication.", "Structure: (1) Current degree/specialization, (2) 1-2 measurable technical projects or internships, (3) Why this company/role fits your strengths."),
    _hq_beh("self-introduction", "Why Should We Hire You?", "Why are you a strong match for this entry-level engineering role?", "Connect role requirements directly to demonstrated proof from projects and problem-solving habits.", "Highlight 2-3 core competencies (e.g., backend fundamentals, quick learning, ownership) backed by concrete project examples."),
    _hq_beh("self-introduction", "Unique Value Beyond Resume", "What is one quality or experience not immediately obvious from your resume?", "Show self-awareness, curiosity, or resilience relevant to team collaboration.", "Share a real initiative (mentoring peers, organizing a hackathon, debugging a tough lab issue) and what it taught you."),
    _hq_mcq("self-introduction", "Opening Tone Best Practice", "When starting an HR interview, which practice creates the best impression?", [("Interrupting to ask about leaves immediately", False), ("Maintaining clear eye contact, concise pacing, and authentic enthusiasm", True), ("Memorizing robotic buzzwords", False), ("Speaking negatively about previous teammates", False)], "Authentic, structured delivery builds trust quickly."),

    # Strengths and weaknesses (4)
    _hq_mcq("strengths-and-weaknesses", "Discussing a Real Weakness", "How should you present a weakness in an HR interview?", [("Claim you have no weaknesses", False), ("Share a genuine non-fatal growth area and concrete steps you take to manage it", True), ("Disguise bragging as 'I work too hard'", False), ("Highlight a core disqualifying flaw like missing deadlines", False)], "Interviewers value self-awareness and active self-improvement over rehearsed clichés."),
    _hq_beh("strengths-and-weaknesses", "Greatest Technical Strength", "Describe your strongest professional skill and a specific situation where it created impact.", "Anchor claims in measurable outcomes rather than adjectives.", "Name the strength (e.g., systematic debugging), give a specific incident, and quantify the result (reduced bug resolution time)."),
    _hq_beh("strengths-and-weaknesses", "Area of Active Improvement", "Tell me about a skill you are currently working to improve.", "Demonstrate honesty paired with deliberate practice.", "Describe the gap, the routine/tool you adopted to address it, and recent progress."),
    _hq_beh("strengths-and-weaknesses", "Handling Constructive Criticism", "Describe a time you received tough feedback on your work. How did you respond?", "Shows coachability and emotional maturity.", "Explain the feedback without defensiveness, the changes you made, and how you verified improvement."),

    # Career objectives (4)
    _hq_mcq("career-objectives", "Short-Term vs Long-Term Goals", "What makes a 'Where do you see yourself in 3–5 years?' answer effective?", [("Saying you plan to switch careers in 6 months", False), ("Showing ambition to deepen technical/domain mastery and take growing ownership within the company", True), ("Demanding VP title in year one", False), ("Saying you have no plans", False)], "Demonstrates commitment, realistic progression, and alignment with the company's growth path."),
    _hq_beh("career-objectives", "Why This Company?", "What motivates you to apply specifically to our organization?", "Research the company's products, engineering culture, and domain before answering.", "Cite specific products, engineering challenges, or training programs that align with your skills."),
    _hq_beh("career-objectives", "3-Year Career Roadmap", "Where do you see yourself growing over the next three years?", "Balance technical depth with collaborative leadership.", "Outline Year 1 (master codebase & delivery), Year 2 (own features end-to-end), Year 3 (mentor juniors & guide architecture)."),
    _hq_beh("career-objectives", "Transitioning Between Technologies", "How would you feel if assigned to a tech stack different from your college projects?", "Shows adaptability and strong CS fundamentals.", "Emphasize that core CS principles transfer across stacks and share an example of learning a new language/framework quickly."),

    # Leadership (4)
    _hq_beh("leadership", "Leading Without Formal Authority", "Tell me about a time you took initiative to lead a team when no formal leader was assigned.", "Leadership in early career often means stepping up to organize ambiguity.", "Use STAR: clarify how you aligned teammates, divided milestones, unblocked risks, and delivered."),
    _hq_beh("leadership", "Motivating a Struggling Teammate", "Describe a situation where a team member fell behind on a shared deadline.", "Focus on empathy, root-cause check-in, and pragmatic re-scoping.", "Explain how you checked in privately, redistributed or paired on tasks, and protected the team deliverable."),
    _hq_mcq("leadership", "Delegation Principle", "When leading a group project, what is the most effective delegation practice?", [("Doing all the work yourself", False), ("Matching tasks to teammates' strengths while setting clear expectations and checkpoints", True), ("Assigning tasks without deadlines", False), ("Blaming others publicly for delays", False)], "Clear ownership and regular check-ins empower teammates and catch blockers early."),
    _hq_beh("leadership", "Taking Ownership of a Mistake", "Tell me about a time a decision you made did not work out as planned.", "Accountability without blame-shifting is a hallmark of strong ownership.", "State what went wrong, how you mitigated the impact quickly, and what process change prevented recurrence."),

    # Teamwork (4)
    _hq_beh("teamwork", "Cross-Functional Collaboration", "Describe a project where you collaborated with peers having very different skills or viewpoints.", "Highlights communication adaptability.", "Explain how you established shared terminology, listened actively, and integrated diverse inputs."),
    _hq_mcq("teamwork", "Effective Team Communication", "During remote or hybrid project work, what best prevents duplicated effort?", [("Working silently until demo day", False), ("Documenting task ownership, keeping PRs small, and sharing concise status updates", True), ("Messaging only at midnight", False), ("Ignoring code reviews", False)], "Transparent written communication and small PRs reduce merge conflicts and surprises."),
    _hq_beh("teamwork", "Supporting Team Success Over Ego", "Share an example where you compromised on your preferred approach for the benefit of the team.", "Shows pragmatism and low ego.", "Describe the trade-offs, why the alternative made sense for timeline/maintainability, and the outcome."),
    _hq_beh("teamwork", "Onboarding Into an Existing Group", "How do you integrate smoothly when joining an already established team?", "Listening, asking thoughtful questions, and delivering small wins early.", "Explain how you study existing docs/conventions, clarify expectations, and volunteer for starter tasks."),

    # Conflict resolution (4)
    _hq_mcq("conflict-resolution", "Technical Disagreement Resolution", "Two teammates disagree strongly on a database schema choice. What is the healthiest next step?", [("Escalate angrily immediately", False), ("Compare both options objectively against requirements, latency, and maintainability criteria", True), ("Flip a coin", False), ("Refuse to participate", False)], "Grounding disagreements in measurable engineering trade-offs removes personal ego."),
    _hq_beh("conflict-resolution", "Resolving Interpersonal Friction", "Tell me about a disagreement with a teammate and how you resolved it professionally.", "Demonstrates active listening and constructive dialogue.", "Use STAR: focus on private respectful discussion, finding common goals, and reaching agreement."),
    _hq_beh("conflict-resolution", "Handling Unfair Task Distribution", "What would you do if a teammate consistently missed agreed contributions before a deadline?", "Balances empathy with escalation discipline.", "Discuss addressing it 1-on-1 first to identify blockers, re-baselining tasks, and escalating early if risk persists."),
    _hq_beh("conflict-resolution", "Disagreeing With a Mentor/Manager", "Describe a time you respectfully disagreed with a senior or professor's technical suggestion.", "Shows courage paired with data and respect.", "Explain how you prepared evidence/prototype benchmarks and accepted the final decision gracefully."),

    # Problem-solving (4)
    _hq_beh("problem-solving", "Debugging Under Pressure", "Tell me about the toughest bug or technical roadblock you solved under a tight deadline.", "Reveals structured root-cause analysis.", "Walk through hypothesis formation, isolating variables, logs/tests used, and final fix."),
    _hq_beh("problem-solving", "Solving Ambiguous Requirements", "Describe a time you had to build something when initial specifications were incomplete.", "Shows proactive clarification and iterative delivery.", "Explain how you asked targeted questions, built a minimal prototype, and validated assumptions early."),
    _hq_mcq("problem-solving", "Root-Cause Analysis Habit", "After resolving a production bug, what completes high-maturity problem-solving?", [("Deleting error logs", False), ("Adding a regression test and documenting preventive lessons", True), ("Never touching the module again", False), ("Restarting the server daily", False)], "Regression tests ensure the same defect cannot silently reappear."),
    _hq_beh("problem-solving", "Learning a New Tool Quickly", "Give an example where you had to learn an unfamiliar technology rapidly to complete a task.", "Demonstrates self-directed learning.", "Share how you used official docs, small spikes, and testing to become productive quickly."),

    # Situational questions (5)
    _hq_mcq("situational-questions", "Impossible Deadline Scenario", "You realize two days before release that a feature cannot be completed safely at full scope. What should you do?", [("Hide the delay until release day", False), ("Communicate early to stakeholders with options (e.g., phased scope or revised timeline)", True), ("Skip all testing and deploy broken code", False), ("Turn off notifications", False)], "Early transparent communication enables smart scope trade-offs instead of last-minute failures."),
    _hq_mcq("situational-questions", "Discovering a Security Flaw", "While reviewing code, you notice an API endpoint exposes sensitive user fields without authorization. What do you do?", [("Ignore it because it isn't your ticket", False), ("Report/flag it immediately to the team lead and fix/block the exposure before release", True), ("Post the exploit publicly on social media", False), ("Wait until next quarter", False)], "Security vulnerabilities require prompt responsible disclosure and remediation."),
    _hq_beh("situational-questions", "Handling Competing Priorities", "If given two urgent tasks from two different leads at the same time, how do you decide?", "Shows structured prioritization and stakeholder alignment.", "Clarify business impact/deadlines, propose an order, and align both leads transparently."),
    _hq_beh("situational-questions", "Relocation & Shift Flexibility", "How do you approach relocating or working across overlapping time zones with global teams?", "Provide an honest, practical response regarding flexibility and communication habits.", "Express openness/readiness clearly and mention async documentation habits for distributed collaboration."),
    _hq_beh("situational-questions", "First 90 Days Plan", "If hired, what will you focus on during your first 30–90 days?", "Shows realism and eagerness to contribute safely.", "30 days: learn codebase, tools, and team norms; 60 days: deliver scoped tickets independently; 90 days: own a small feature and improve docs/tests."),

    # Project-related questions (5)
    _hq_beh("project-related-questions", "Architecture of Your Flagship Project", "Walk me through the architecture, database schema, and key design decisions of your main project.", "Tests whether you genuinely understand the code you built.", "Explain components, API flow, DB choices, trade-offs made, and what you would improve at scale."),
    _hq_beh("project-related-questions", "Hardest Technical Trade-off", "What was one major design trade-off you made in your project and why?", "Every real engineering project involves trade-offs.", "Contrast two viable options (e.g., normalization vs query speed, monolith vs microservices) and justify your choice."),
    _hq_beh("project-related-questions", "Security & Validation in Projects", "How did you secure authentication, input validation, and data access in your project?", "Demonstrates security awareness beyond happy paths.", "Cover password hashing, RBAC checks, parameterized queries, input validation, and safe error messages."),
    _hq_beh("project-related-questions", "If You Rebuilt It Today", "If you had two more months to improve your flagship project, what would you enhance first?", "Shows critical self-review and engineering maturity.", "Prioritize automated tests, observability, performance indexing, or edge-case hardening."),
    _hq_mcq("project-related-questions", "Explaining Team Projects Honestly", "When presenting a group project in an interview, how should you describe your role?", [("Claim you built every line alone", False), ("Clearly distinguish your specific modules/contributions while crediting teammates", True), ("Skip technical details completely", False), ("Criticize your teammates' code", False)], "Honest ownership of your exact contributions holds up under deep follow-up questioning."),

    # Salary expectations (4)
    _hq_mcq("salary-expectations", "Answering Salary Expectations as a Fresher", "When asked about salary expectations during campus or entry-level interviews, what is the best approach?", [("Quote an arbitrary extreme figure", False), ("Express flexibility based on standard company compensation bands while citing market research if asked for a range", True), ("Refuse to speak further", False), ("Ask for cash bonuses only", False)], "Researching market bands and prioritizing growth/role fit keeps negotiations constructive."),
    _hq_beh("salary-expectations", "Compensation vs Learning Growth", "How do you weigh compensation against learning opportunities early in your career?", "Demonstrate long-term career thinking.", "Explain that fair market compensation matters, alongside strong mentorship, engineering rigor, and growth scope."),
    _hq_mcq("salary-expectations", "Evaluating Total Compensation", "Beyond base salary, what components are part of total compensation?", [("Only office snacks", False), ("Base pay, benefits/insurance, performance bonuses, equity/RSUs, and learning stipends", True), ("Only commuting time", False), ("Number of meetings", False)], "Evaluating total package and growth trajectory gives a complete picture."),
    _hq_beh("salary-expectations", "Handling Multiple Offers Professionally", "If you hold another offer, how should you communicate it respectfully?", "Transparency without arrogance.", "Share timelines honestly so recruiters can expedite decisions respectfully."),

    # Workplace ethics (4)
    _hq_mcq("workplace-ethics", "Handling Confidential Data", "You accidentally receive a spreadsheet containing confidential employee salaries. What is the ethical action?", [("Forward it to friends", False), ("Do not share or copy it; notify the sender/IT security immediately and delete it per policy", True), ("Save a personal backup", False), ("Post questions about it in public chat", False)], "Protecting confidentiality and reporting accidental exposure promptly upholds workplace integrity."),
    _hq_mcq("workplace-ethics", "Code Licensing & Plagiarism", "Before copying third-party open-source code into a company product, what must an engineer verify?", [("Nothing if it compiles", False), ("Software license compatibility (e.g., MIT/Apache vs restrictive copyleft) and attribution rules", True), ("Only the author's age", False), ("Whether variable names are short", False)], "License compliance protects the organization from legal exposure."),
    _hq_beh("workplace-ethics", "Ethical Dilemma Example", "How would you handle pressure from a peer to falsify a test report to meet a project deadline?", "Integrity under pressure is non-negotiable.", "Explain refusing to falsify results, communicating actual risks clearly, and collaborating on a real fix or scope adjustment."),
    _hq_mcq("workplace-ethics", "Using Personal Devices for Company Code", "Why do organizations restrict copying proprietary source code onto personal cloud drives?", [("To slow developers down", False), ("To protect intellectual property, customer data, and compliance boundaries", True), ("Because personal laptops lack RAM", False), ("To save electricity", False)], "Data-loss prevention policies safeguard customer trust and IP."),

    # STAR method questions (5)
    _hq_mcq("star-method-questions", "STAR Acronym Meaning", "In behavioural interviewing, what does the `STAR` framework stand for?", [("Strategy, Tactics, Analysis, Review", False), ("Situation, Task, Action, Result", True), ("Skills, Training, Attitude, Readiness", False), ("Summary, Timeline, Agreement, Report", False)], "STAR structures behavioural stories into context (S/T), your personal contribution (A), and measurable impact (R)."),
    _hq_mcq("star-method-questions", "Common STAR Pitfall", "What is the most frequent mistake candidates make in the `Action` part of STAR?", [("Speaking in 'we' instead of clearly explaining 'I' actions you personally performed", True), ("Explaining the context briefly", False), ("Quantifying the result", False), ("Keeping answers under 2 minutes", False)], "Interviewers evaluate *your* individual judgment and actions, not just the group's outcome."),
    _hq_beh("star-method-questions", "STAR: Delivering Under Tight Deadlines", "Using the STAR method, tell me about a time you delivered high-quality work under an urgent deadline.", "Ensure roughly 50% of the answer focuses on your specific Actions and verifiable Result.", "Situation -> Task -> Specific Actions you took (prioritization, automation, testing) -> Quantified Result."),
    _hq_beh("star-method-questions", "STAR: Going Above and Beyond", "Using STAR, share a time you proactively improved a process or helped a teammate without being asked.", "Demonstrates initiative and ownership mindset.", "Describe the friction spotted (S/T), the improvement you built/shared (A), and time/errors saved (R)."),
    _hq_beh("star-method-questions", "STAR: Adapting to Sudden Change", "Using STAR, describe a time project requirements changed midway and how you adapted.", "Shows resilience and structured execution.", "Highlight calm re-evaluation, stakeholder check-in, modular refactoring, and successful delivery."),
]
