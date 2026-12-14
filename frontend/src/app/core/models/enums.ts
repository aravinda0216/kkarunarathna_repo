// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.

export type Role =
  | 'APPLICANT'
  | 'POLICY_MANAGER'
  | 'UNDERWRITER'
  | 'OPERATIONS'
  | 'ADMIN';

export type ApplicationState =
  | 'SUBMITTED'
  | 'SCORED'
  | 'AUTO_APPROVED'
  | 'AUTO_REJECTED'
  | 'MANUAL_REVIEW'
  | 'OVERRIDDEN'
  | 'DOCS_PENDING'
  | 'DOCS_VERIFIED'
  | 'APPROVED'
  | 'REJECTED'
  | 'DISBURSED'
  | 'ACTIVE'
  | 'CLOSED';

export type DecisionOutcome =
  | 'AUTO_APPROVE'
  | 'AUTO_REJECT'
  | 'MANUAL_REVIEW'
  | 'APPROVE'
  | 'REJECT'
  | 'OVERRIDE';

export type DocumentStatus =
  | 'PENDING'
  | 'UPLOADED'
  | 'VERIFIED'
  | 'REJECTED';

export type Bucket =
  | 'CURRENT'
  | 'DPD_30'
  | 'DPD_60'
  | 'DPD_90'
  | 'NPA';

export type LoanState =
  | 'APPROVED'
  | 'ACTIVE'
  | 'CLOSED';

export type PolicyStatus =
  | 'ACTIVE'
  | 'SUPERSEDED';

export type PolicySource =
  | 'SEED'
  | 'EDITOR'
  | 'POLICY_MIGRATION';

export type FundingSource =
  | 'NEFT-STUB'
  | 'RTGS-STUB'
  | 'IMPS-STUB';

export type PaymentStatus =
  | 'UNPAID'
  | 'PARTIALLY_PAID'
  | 'PAID';

export type AuditAction =
  | 'POLICY_PUBLISHED'
  | 'APPLICATION_SUBMITTED'
  | 'DOCUMENT_UPLOADED'
  | 'DOCUMENT_VERIFIED'
  | 'DOCUMENT_REJECTED'
  | 'REUPLOAD_REQUESTED'
  | 'APPLICATION_REJECTED'
  | 'LOAN_APPROVED'
  | 'LOAN_DISBURSED'
  | 'REPAYMENT_POSTED'
  | 'LOAN_CLOSED'
  | 'DECISION_OVERRIDDEN'
  | 'BUSINESS_DATE_ADVANCED'
  | 'EOD_RUN'
  | 'SIGNED_IN';

export type ErrorCode =
  | 'UNAUTHENTICATED'
  | 'FORBIDDEN'
  | 'NOT_FOUND'
  | 'INVALID_STATE'
  | 'VALIDATION_ERROR'
  | 'POLICY_VIOLATION'
  | 'RATE_LIMITED'
  | 'INTERNAL_ERROR';

/** Display labels (BRD 11.1 state names, data-models.md 1.1 bucket labels). */
export const APPLICATION_STATE_LABELS: Record<ApplicationState, string> = {
  SUBMITTED: 'Submitted',
  SCORED: 'Scored',
  AUTO_APPROVED: 'Auto approved',
  AUTO_REJECTED: 'Auto rejected',
  MANUAL_REVIEW: 'Manual review',
  OVERRIDDEN: 'Overridden',
  DOCS_PENDING: 'Documents pending',
  DOCS_VERIFIED: 'Documents verified',
  APPROVED: 'Approved',
  REJECTED: 'Rejected',
  DISBURSED: 'Disbursed',
  ACTIVE: 'Active',
  CLOSED: 'Closed',
};

export const BUCKET_LABELS: Record<Bucket, string> = {
  CURRENT: 'Current',
  DPD_30: 'DPD-30',
  DPD_60: 'DPD-60',
  DPD_90: 'DPD-90',
  NPA: 'NPA',
};

export const ROLE_LABELS: Record<Role, string> = {
  APPLICANT: 'Applicant',
  POLICY_MANAGER: 'Policy manager',
  UNDERWRITER: 'Underwriter',
  OPERATIONS: 'Operations',
  ADMIN: 'Administrator',
};
