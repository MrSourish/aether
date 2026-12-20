export type CoreState = "idle" | "listening" | "processing" | "speaking" | "error";

export type AssistantPreferences = {
  name: string;
  voice_language: "en-US" | "hi-IN";
  voice_gender: "male" | "female";
  default_workspace: "personal" | "professional";
};

export type NavSectionId =
  | "home"
  | "workspace"
  | "identity"
  | "personality"
  | "behaviour"
  | "interests"
  | "preferences"
  | "values"
  | "relationships"
  | "goals"
  | "experiences"
  | "memory"
  | "knowledge"
  | "domains"
  | "predictions"
  | "imports"
  | "training"
  | "development"
  | "github"
  | "deployment"
  | "analytics"
  | "models"
  | "security"
  | "settings";

export interface NavItem {
  id: NavSectionId;
  label: string;
  group: string;
}

export interface IntelligenceRecord {
  id: string;
  category: string;
  subcategory: string;
  title: string;
  description: string;
  confidence_score: number;
  verification_status: string;
  validity_status: string;
  supporting_evidence?: string | null;
  observed_at: string;
}

export interface MemoryItem {
  id: string;
  category: string;
  content: string;
  confidence: number;
  importance: number;
  verification_status: string;
  validity_status: string;
  source_reference?: string | null;
  created_at: string;
}
