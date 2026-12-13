export type UserRole = "student" | "coach" | "admin";

export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  status: string;
  timezone: string;
  xp_points: number;
  current_streak: number;
  longest_streak: number;
  leaderboard_opt_in: boolean;
  last_login_at?: string | null;
}

export interface CategoryItem {
  id: number;
  name: string;
  slug: string;
  domain_type: "technical" | "aptitude" | "hr";
  description?: string | null;
  topics: { id: number; name: string; slug: string; description?: string | null }[];
}

export interface QuestionOptionItem {
  id: number;
  option_key: string;
  option_text: string;
  option_order: number;
  is_correct?: boolean;
}

export interface QuestionItem {
  id: number;
  title: string;
  description: string;
  category_id: number;
  category_name?: string | null;
  domain_type?: string | null;
  topic_id: number;
  topic_name?: string | null;
  question_type: string;
  difficulty: "easy" | "medium" | "hard";
  expected_time_seconds: number;
  max_marks: number;
  job_role_tags: string[];
  tags: string[];
  status: string;
  is_bookmarked: boolean;
  options: QuestionOptionItem[];
  correct_answer_text?: string | null;
  explanation?: string;
  reference_solution?: string | null;
}

export interface PaginatedResult<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
