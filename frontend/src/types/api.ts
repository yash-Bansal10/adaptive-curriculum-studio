export type UserRole = "student" | "teacher";
export type BloomLevel =
  | "Remember"
  | "Understand"
  | "Apply"
  | "Analyze"
  | "Evaluate"
  | "Create";
export type NodeStatus = "locked" | "active" | "remedial" | "mastered";
export type AssignmentType = "conceptual" | "scenario" | "python_coding";

export interface UserPublicDTO {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  user: UserPublicDTO;
}

export interface SyllabusDTO {
  id: string;
  user_id: string;
  title: string;
  source_type: "pdf" | "topic";
  chunk_count: number;
  created_at: string;
}

export interface ChunkHitDTO {
  chunk_id: string;
  syllabus_id: string;
  page_or_section: string;
  text: string;
  score: number;
}

export interface DiagnosticQuestionItem {
  id: string;
  question: string;
  hint: string;
}

export interface DiagnosticResponse {
  session_id: string;
  syllabus_id: string;
  questions: DiagnosticQuestionItem[];
}

export interface DAGNodeDTO {
  node_key: string;
  title: string;
  description: string;
  bloom_level: BloomLevel;
  status: NodeStatus;
  mastery_score: number;
  is_remedial: boolean;
  source_citation: string;
  order_index: number;
}

export interface DAGEdgeDTO {
  source_node_key: string;
  target_node_key: string;
}

export interface CriticDiffDTO {
  stage: "curriculum" | "assignment";
  revision: number;
  rejected_summary: string;
  reason: string;
  revised_summary: string;
}

export interface CurriculumDAGDTO {
  id: string;
  user_id: string;
  syllabus_id: string;
  learner_id: string;
  title: string;
  session_id?: string;
  nodes: DAGNodeDTO[];
  edges: DAGEdgeDTO[];
  critic_diffs: CriticDiffDTO[];
  created_at: string;
}

export interface MisconceptionDTO {
  id: string;
  learner_id: string;
  curriculum_id: string;
  node_key: string;
  summary: string;
  root_cause: string;
  resolved: boolean;
  created_at: string;
}

export interface LearnerDTO {
  id: string;
  user_id: string;
  syllabus_id: string;
  diagnostic_score: number;
  learning_pace: string;
  misconceptions: MisconceptionDTO[];
  created_at: string;
}

export interface AssignmentDTO {
  id: string;
  curriculum_id: string;
  node_key: string;
  assignment_type: AssignmentType;
  prompt: string;
  rubric: string[];
  starter_code: string;
  unit_tests: string;
  created_at: string;
}

export interface CurriculumDetailDTO {
  dag: CurriculumDAGDTO;
  learner: LearnerDTO;
  assignments: AssignmentDTO[];
  misconceptions: MisconceptionDTO[];
  session_id: string;
}

export interface AttemptDTO {
  id: string;
  assignment_id: string;
  user_id: string;
  submitted_answer: string;
  score: number;
  passed: boolean;
  feedback: string;
  sandbox_output: string;
  created_at: string;
}

export interface EvaluationResponseDTO {
  attempt: AttemptDTO;
  evaluation: {
    score: number;
    passed: boolean;
    feedback: string;
    action: string;
  };
  updated_dag: CurriculumDAGDTO;
  injected_remedial_node: DAGNodeDTO | null;
  remedial_assignment: AssignmentDTO | null;
  diagnosed_misconception: MisconceptionDTO | null;
}

export interface SlideCardDTO {
  title: string;
  explanation: string;
  mermaid_diagram: string;
  key_takeaway: string;
  source_citation: string;
}

export interface ExplainerResponseDTO {
  node_key: string;
  node_title: string;
  mode: "notebooklm_video" | "live_slides";
  summary: string;
  video_url: string | null;
  slides: SlideCardDTO[];
}

export interface TelemetryEventDTO {
  session_id: string;
  agent_name: string;
  event_type: string;
  provider: string;
  cached: boolean;
  latency_ms: number;
  details: Record<string, unknown>;
  timestamp: string;
}

export interface SessionMetricsDTO {
  session_id: string;
  total_calls: number;
  critic_rejections: number;
  cache_hits: number;
  avg_latency_ms: number;
  provider_counts: Record<string, number>;
  events: TelemetryEventDTO[];
}

export interface WeeklyStudyBlockDTO {
  day: "Monday" | "Tuesday" | "Wednesday" | "Thursday" | "Friday" | "Saturday" | "Sunday";
  focus_node_key: string;
  focus_title: string;
  priority: "remedial" | "active" | "review";
  duration_minutes: number;
  task_summary: string;
  source_citation: string;
}

export interface WeeklyReminderResponseDTO {
  curriculum_id: string;
  session_id: string;
  agent_name: string;
  weekly_goal: string;
  pace_note: string;
  total_minutes: number;
  student_situation: "weak" | "normal" | "baseline_fallback";
  profile_mode: "calibrated" | "baseline_fallback";
  completed_assignments: number;
  schedule: WeeklyStudyBlockDTO[];
  reminder_tip: string;
}
