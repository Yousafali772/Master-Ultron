export interface TaskItem {
  id: string;
  line_number: number;
  category: string;
  title: string;
  completed: boolean;
  priority: "high" | "medium" | "low";
  due_date: string;
}

export interface IntegrationStatusItem {
  name: string;
  display_name: string;
  status: string;
  configured: boolean;
  last_sync: string | null;
  last_error: string | null;
}

export interface SettingItem {
  key: string;
  label: string;
  category: string;
  is_secret: boolean;
  has_value: boolean;
  value: string;
  source: string;
}

export interface ChatMessage {
  id?: number;
  role: "user" | "assistant" | "system";
  content: string;
  created_at?: string;
}

export interface ApprovalItem {
  id: number;
  action_type: string;
  title: string;
  summary: string;
  payload: Record<string, unknown>;
  status: string;
  requested_by: string;
  decision_note?: string;
  execution_result?: string;
  created_at: string;
}

export interface MemoryItem {
  id: number;
  content: string;
  category: string;
  source: string;
  is_sensitive: boolean;
  created_at: string;
}
