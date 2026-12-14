// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.
import type { MoneyInput, RateInput } from './common.models';
import type { PolicySource, PolicyStatus } from './enums';

export interface RequiredDocument {
  document_type: string;
  label: string;
}

export interface PolicyProduct {
  code: string;
  name: string;
  min_monthly_income: MoneyInput;
  min_age: number;
  max_age: number;
  min_amount: MoneyInput;
  max_amount: MoneyInput;
  min_tenure_months: number;
  max_tenure_months: number;
  annual_rate: RateInput;
  auto_approve_score: number;
  auto_reject_score: number;
  required_documents: RequiredDocument[];
}

export interface ReasonCode {
  code: string;
  internal_description: string;
  customer_message: string;
}

export interface PolicyDocument {
  schema_version: number;
  products: PolicyProduct[];
  reason_codes: ReasonCode[];
}

export interface PolicyVersionSummary {
  version: number;
  status: PolicyStatus;
  published_by: string;
  published_by_name: string | null;
  published_at: string;
  change_note: string;
  source: PolicySource;
}

export interface PolicyVersionDetail extends PolicyVersionSummary {
  document: PolicyDocument;
}

export interface PolicyValidationError {
  product_code: string | null;
  field: string;
  message: string;
}

export interface PolicyValidateRequest {
  document: Record<string, unknown>;
}

export interface PolicyValidationResult {
  valid: boolean;
  errors: PolicyValidationError[];
}

export interface PolicyPublishRequest {
  document: PolicyDocument;
  change_note: string;
}

export interface PolicyVersionPage {
  items: PolicyVersionSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface PolicyEditorMetadata {
  required_reason_codes: string[];
  document_types: RequiredDocument[];
}
