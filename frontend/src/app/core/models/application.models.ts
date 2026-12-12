// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.
import type { Money, MoneyInput, Rate } from './common.models';
import type { ApplicationState, DecisionOutcome, DocumentStatus, Role } from './enums';

export interface ApplicationCreateRequest {
  product_code: string;
  amount: MoneyInput;
  tenure_months: number;
  declared_monthly_income: MoneyInput;
  date_of_birth: string;
  pan: string;
  aadhaar: string;
}

export interface ReasonCodeView {
  code: string;
  customer_message: string;
  internal_description: string | null;
}

export interface DecisionView {
  id: string;
  outcome: DecisionOutcome;
  reason_codes: ReasonCodeView[];
  customer_messages: string[];
  policy_version: number;
  decided_by: string;
  decided_by_role: Role | null;
  comment: string | null;
  decided_at: string;
  business_date: string;
}

export interface BureauFlags {
  prior_default: boolean;
  recent_delinquency: boolean;
  high_existing_emi: boolean;
}

export interface DocumentView {
  id: string;
  application_id: string;
  document_type: string;
  label: string;
  position: number;
  status: DocumentStatus;
  filename: string | null;
  content_type: 'application/pdf' | 'image/jpeg' | 'image/png' | null;
  size_bytes: number | null;
  uploaded_at: string | null;
  rejection_reason: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
}

export interface DocumentActionResult {
  id: string;
  application_id: string;
  document_type: string;
  label: string;
  position: number;
  status: DocumentStatus;
  filename: string | null;
  content_type: 'application/pdf' | 'image/jpeg' | 'image/png' | null;
  size_bytes: number | null;
  uploaded_at: string | null;
  rejection_reason: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  application_state: ApplicationState;
}

export interface DocumentCounts {
  pending: number;
  uploaded: number;
  verified: number;
  rejected: number;
  total: number;
}

export interface TimelineEntry {
  from_state: ApplicationState | null;
  to_state: ApplicationState;
  business_date: string;
  changed_at: string;
}

export interface OverrideView {
  id: string;
  application_id: string;
  admin_id: string;
  original_outcome: 'AUTO_REJECT';
  reason_code: string;
  comment: string;
  policy_version: number;
  created_at: string;
}

export interface ApplicationSummary {
  id: string;
  applicant_id: string;
  applicant_name: string;
  product_code: string;
  product_name: string;
  amount: Money;
  tenure_months: number;
  state: ApplicationState;
  policy_version: number;
  latest_outcome: DecisionOutcome;
  score: number | null;
  document_counts: DocumentCounts;
  submitted_at: string;
  updated_at: string;
}

export interface ApplicationDetail {
  id: string;
  applicant_id: string;
  applicant_name: string;
  product_code: string;
  product_name: string;
  amount: Money;
  tenure_months: number;
  state: ApplicationState;
  policy_version: number;
  latest_outcome: DecisionOutcome;
  score: number | null;
  document_counts: DocumentCounts;
  submitted_at: string;
  updated_at: string;
  annual_rate: Rate;
  declared_monthly_income: Money;
  date_of_birth: string;
  pan_masked: string;
  aadhaar_masked: string;
  submitted_business_date: string;
  bureau_flags: BureauFlags | null;
  decision: DecisionView;
  decisions: DecisionView[];
  documents: DocumentView[];
  timeline: TimelineEntry[];
  loan_id: string | null;
  override: OverrideView | null;
}

export interface ApplicationStateResult {
  id: string;
  state: ApplicationState;
  loan_id: string | null;
}

export interface RejectDocumentRequest {
  reason: string;
}

export interface RequestReuploadRequest {
  comment?: string;
}

export interface RejectApplicationRequest {
  reason_code: string;
  comment: string;
}

export interface OverrideRequest {
  reason_code: string;
  comment: string;
}

export interface OverrideResult {
  id: string;
  state: ApplicationState;
  override: OverrideView;
}

export interface ApplicationPage {
  items: ApplicationSummary[];
  total: number;
  limit: number;
  offset: number;
}
