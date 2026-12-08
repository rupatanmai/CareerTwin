-- =============================================================================
-- CareerTwin Shared SQLite3 Schema (careertwin.db)
-- Single shared database used by all 8 Core Features and Career/Placement.
-- =============================================================================

PRAGMA foreign_keys = ON;

-- 1. Students & Onboarding Profiles
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    target_role TEXT NOT NULL DEFAULT 'Full Stack Developer',
    experience_level TEXT NOT NULL DEFAULT 'Beginner',
    daily_study_minutes INTEGER NOT NULL DEFAULT 60,
    academic_details TEXT NOT NULL DEFAULT '',
    technical_skills_json TEXT NOT NULL DEFAULT '[]',
    learning_preferences TEXT NOT NULL DEFAULT 'Hands-on Practice',
    career_interests TEXT NOT NULL DEFAULT '',
    avatar_url TEXT NOT NULL DEFAULT '',
    xp INTEGER NOT NULL DEFAULT 0,
    current_streak INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Master Curriculum Topics
CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL DEFAULT 'Beginner',
    role_relevance TEXT NOT NULL DEFAULT 'All',
    description TEXT NOT NULL
);

-- 3. CENTRAL MODULE: Learner Behaviour Analysis Profiles
CREATE TABLE IF NOT EXISTS learner_behaviour_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER UNIQUE NOT NULL,
    overall_mastery REAL NOT NULL DEFAULT 0.0,
    consistency_score REAL NOT NULL DEFAULT 0.0,
    retention_health REAL NOT NULL DEFAULT 100.0,
    learning_pace TEXT NOT NULL DEFAULT 'Steady',
    dominant_mistake_pattern TEXT NOT NULL DEFAULT 'None yet',
    weakest_topics_json TEXT NOT NULL DEFAULT '[]',
    behaviour_summary TEXT NOT NULL DEFAULT 'Profile initialized. Complete a baseline assessment to calibrate.',
    recommended_focus_mode TEXT NOT NULL DEFAULT 'Balanced',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 4. Feature 6: Practical Skill Assessments
CREATE TABLE IF NOT EXISTS assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    assessment_type TEXT NOT NULL DEFAULT 'practical',
    difficulty TEXT NOT NULL DEFAULT 'Beginner',
    prompt TEXT NOT NULL,
    expected_concepts_json TEXT NOT NULL DEFAULT '[]',
    rubric_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
);

-- 5. Student Assessment Attempts & Scores
CREATE TABLE IF NOT EXISTS assessment_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    assessment_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    submitted_answer TEXT NOT NULL,
    score REAL NOT NULL DEFAULT 0.0,
    time_taken_sec INTEGER NOT NULL DEFAULT 0,
    ai_feedback TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
);

-- 6. Feature 3: Smart Weakness Detector (Granular Mistake Logs)
CREATE TABLE IF NOT EXISTS mistake_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    attempt_id INTEGER,
    mistake_type TEXT NOT NULL DEFAULT 'concept_gap',
    mistake_detail TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'medium',
    resolved INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE,
    FOREIGN KEY (attempt_id) REFERENCES assessment_attempts(id) ON DELETE SET NULL
);

-- 7. Feature 2: Adaptive Learning Routine (Tasks / Study Blocks)
CREATE TABLE IF NOT EXISTS adaptive_routines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    scheduled_date TEXT NOT NULL,
    task_title TEXT NOT NULL,
    task_type TEXT NOT NULL DEFAULT 'learn',
    duration_min INTEGER NOT NULL DEFAULT 30,
    priority INTEGER NOT NULL DEFAULT 2,
    status TEXT NOT NULL DEFAULT 'pending',
    reason TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
);

-- 8. Task and Reminder History (Tracks pending tasks, completed tasks & reminders)
CREATE TABLE IF NOT EXISTS task_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    task_id INTEGER NOT NULL,
    reminder_sent_at TIMESTAMP DEFAULT NULL,
    completion_status TEXT NOT NULL DEFAULT 'pending',
    completed_at TIMESTAMP DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES adaptive_routines(id) ON DELETE CASCADE
);

-- 9. Feature 4: Daily Mission and Motivation System
CREATE TABLE IF NOT EXISTS daily_missions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    mission_date TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    xp_reward INTEGER NOT NULL DEFAULT 25,
    difficulty TEXT NOT NULL DEFAULT 'normal',
    completed INTEGER NOT NULL DEFAULT 0,
    completed_at TIMESTAMP DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 10. Feature 7: Smart Study Consistency Monitor
CREATE TABLE IF NOT EXISTS study_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    session_date TEXT NOT NULL,
    minutes_studied INTEGER NOT NULL DEFAULT 0,
    tasks_completed INTEGER NOT NULL DEFAULT 0,
    focus_rating INTEGER NOT NULL DEFAULT 3,
    notes TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 11. Feature 8: Knowledge Retention Tracker
CREATE TABLE IF NOT EXISTS knowledge_retention (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    memory_strength REAL NOT NULL DEFAULT 80.0,
    repetition_count INTEGER NOT NULL DEFAULT 1,
    last_reviewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    next_review_date TEXT NOT NULL,
    UNIQUE(student_id, topic_id),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
);

-- 12. Feature 5: AI Learning Companion History
CREATE TABLE IF NOT EXISTS companion_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    message TEXT NOT NULL,
    context_topics_json TEXT NOT NULL DEFAULT '[]',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 13. Career Guidance: Target Roles & Required Skill Benchmarks
CREATE TABLE IF NOT EXISTS career_roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_name TEXT UNIQUE NOT NULL,
    description TEXT NOT NULL,
    required_skills_json TEXT NOT NULL DEFAULT '[]',
    avg_readiness_threshold REAL NOT NULL DEFAULT 75.0
);

-- 14. Career & Placement: Personalized Placement Preparation Roadmaps
CREATE TABLE IF NOT EXISTS placement_roadmaps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    target_role TEXT NOT NULL,
    readiness_score REAL NOT NULL DEFAULT 0.0,
    skill_gaps_json TEXT NOT NULL DEFAULT '[]',
    roadmap_json TEXT NOT NULL DEFAULT '[]',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 15. Live Users: Real-Time Student Presence & Privacy Settings
CREATE TABLE IF NOT EXISTS user_presence (
    student_id INTEGER PRIMARY KEY,
    current_activity TEXT NOT NULL DEFAULT 'Viewing Behaviour Hub',
    activity_module TEXT NOT NULL DEFAULT 'dashboard',
    last_active_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    show_online_status INTEGER NOT NULL DEFAULT 1,
    show_current_activity INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 16. Live Users: Authenticated Browser Tab & Socket Session Tracking
CREATE TABLE IF NOT EXISTS user_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_token_id TEXT NOT NULL,
    tab_id TEXT NOT NULL DEFAULT 'default',
    student_id INTEGER NOT NULL,
    socket_id TEXT DEFAULT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    connected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    disconnected_at TIMESTAMP DEFAULT NULL,
    UNIQUE(session_token_id, tab_id),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 17. Learning Resource Reading & Understanding Progress
CREATE TABLE IF NOT EXISTS resource_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    resource_id TEXT NOT NULL,
    resource_title TEXT NOT NULL,
    resource_url TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    first_opened_at TIMESTAMP DEFAULT NULL,
    last_accessed_at TIMESTAMP DEFAULT NULL,
    total_time_seconds INTEGER NOT NULL DEFAULT 0,
    visit_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Not Started',
    completed_at TIMESTAMP DEFAULT NULL,
    latest_quiz_score REAL DEFAULT NULL,
    quiz_passed INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, resource_id),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 18. Learning Resource Active Reading Sessions (prevents idle/duplicate time inflation)
CREATE TABLE IF NOT EXISTS resource_reading_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    resource_id TEXT NOT NULL,
    tab_id TEXT NOT NULL DEFAULT 'default',
    started_at TIMESTAMP NOT NULL,
    last_ping_at TIMESTAMP NOT NULL,
    ended_at TIMESTAMP DEFAULT NULL,
    active_seconds INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

-- 19. Learning Resource Quiz Definitions (server-side answer key) & Attempts
CREATE TABLE IF NOT EXISTS resource_quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    resource_id TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    questions_json TEXT NOT NULL,
    generation_method TEXT NOT NULL DEFAULT 'rule_based_fallback',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS resource_quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    quiz_id INTEGER NOT NULL,
    resource_id TEXT NOT NULL,
    topic_name TEXT NOT NULL,
    answers_json TEXT NOT NULL,
    results_json TEXT NOT NULL,
    score REAL NOT NULL,
    passing_threshold REAL NOT NULL DEFAULT 70.0,
    passed INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (quiz_id) REFERENCES resource_quizzes(id) ON DELETE CASCADE
);

-- 20. AI-Verified Roadmap Task Completion Status
CREATE TABLE IF NOT EXISTS roadmap_task_verifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    roadmap_id INTEGER NOT NULL,
    task_index INTEGER NOT NULL,
    topic_name TEXT NOT NULL,
    task_method TEXT NOT NULL DEFAULT 'practical',
    status TEXT NOT NULL DEFAULT 'Not Started',
    attempts_count INTEGER NOT NULL DEFAULT 0,
    latest_score REAL DEFAULT NULL,
    best_score REAL DEFAULT NULL,
    completed_requirements_json TEXT NOT NULL DEFAULT '[]',
    pending_requirements_json TEXT NOT NULL DEFAULT '[]',
    latest_feedback TEXT DEFAULT '',
    verified_at TIMESTAMP DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, roadmap_id, task_index),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (roadmap_id) REFERENCES placement_roadmaps(id) ON DELETE CASCADE
);

-- 21. Server-Side Task Verification Quizzes & Coding/Rubric Challenges
CREATE TABLE IF NOT EXISTS roadmap_task_quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    roadmap_id INTEGER NOT NULL,
    task_index INTEGER NOT NULL,
    topic_name TEXT NOT NULL,
    task_method TEXT NOT NULL,
    questions_json TEXT NOT NULL,
    explanation_prompt TEXT NOT NULL,
    expected_concepts_json TEXT NOT NULL DEFAULT '[]',
    coding_challenge_json TEXT NOT NULL DEFAULT '{}',
    rubric_json TEXT NOT NULL DEFAULT '{}',
    generation_method TEXT NOT NULL DEFAULT 'rule_based_fallback',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (roadmap_id) REFERENCES placement_roadmaps(id) ON DELETE CASCADE
);

-- 22. Roadmap Task Verification Submission History
CREATE TABLE IF NOT EXISTS roadmap_task_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    verification_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    roadmap_id INTEGER NOT NULL,
    task_index INTEGER NOT NULL,
    quiz_id INTEGER NOT NULL,
    quiz_answers_json TEXT NOT NULL DEFAULT '[]',
    quiz_score REAL NOT NULL DEFAULT 0.0,
    submitted_code TEXT DEFAULT '',
    code_test_results_json TEXT NOT NULL DEFAULT '{}',
    practical_exercise_text TEXT DEFAULT '',
    project_url TEXT DEFAULT '',
    project_notes TEXT DEFAULT '',
    explanation_answer TEXT DEFAULT '',
    explanation_score REAL NOT NULL DEFAULT 0.0,
    overall_score REAL NOT NULL DEFAULT 0.0,
    completed_requirements_json TEXT NOT NULL DEFAULT '[]',
    pending_requirements_json TEXT NOT NULL DEFAULT '[]',
    ai_feedback TEXT DEFAULT '',
    passed INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (verification_id) REFERENCES roadmap_task_verifications(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (roadmap_id) REFERENCES placement_roadmaps(id) ON DELETE CASCADE,
    FOREIGN KEY (quiz_id) REFERENCES roadmap_task_quizzes(id) ON DELETE CASCADE
);
