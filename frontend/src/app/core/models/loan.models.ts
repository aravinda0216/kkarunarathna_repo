// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.
import type { Money, MoneyInput, Rate } from './common.models';
import type { ApplicationState, Bucket, FundingSource, LoanState, PaymentStatus, Role } from './enums';

export interface LoanSummary {
  id: string;
  application_id: string;
  applicant_id: string;
  applicant_name: string;
  product_code: string;
  product_name: string;
  approved_amount: Money;
  annual_rate: Rate;
  tenure_months: number;
  emi: Money;
  outstanding_principal: Money;
  outstanding_interest: Money;
  dpd: number;
  bucket: Bucket;
  state: LoanState;
  approved_on: string;
  disbursed_on: string | null;
  next_due_date: string | null;
  total_overdue: Money;
}

export interface DisbursementView {
  id: string;
  loan_id: string;
  released_amount: Money;
  funding_source: FundingSource;
  reference: string;
  operator_id: string;
  business_date: string;
  disbursed_at: string;
}

export interface LoanDetail {
  id: string;
  application_id: string;
  applicant_id: string;
  applicant_name: string;
  product_code: string;
  product_name: string;
  approved_amount: Money;
  annual_rate: Rate;
  tenure_months: number;
  emi: Money;
  outstanding_principal: Money;
  outstanding_interest: Money;
  dpd: number;
  bucket: Bucket;
  state: LoanState;
  approved_on: string;
  disbursed_on: string | null;
  next_due_date: string | null;
  total_overdue: Money;
  policy_version: number;
  total_interest: Money;
  total_payable: Money;
  payoff_amount: Money;
  closed_on: string | null;
  disbursement: DisbursementView | null;
}

export interface InstalmentView {
  instalment_no: number;
  due_date: string;
  opening_balance: Money;
  emi: Money;
  principal: Money;
  interest: Money;
  closing_balance: Money;
  interest_paid: Money;
  principal_paid: Money;
  payment_status: PaymentStatus;
  overdue: boolean;
}

export interface ScheduleView {
  loan_id: string;
  approved_amount: Money;
  annual_rate: Rate;
  tenure_months: number;
  emi: Money;
  total_principal: Money;
  total_interest: Money;
  total_payable: Money;
  instalments: InstalmentView[];
}

export interface RepaymentRequest {
  amount: MoneyInput;
}

export interface RepaymentView {
  id: string;
  loan_id: string;
  amount: Money;
  interest_allocated: Money;
  principal_allocated: Money;
  excess_to_principal: Money;
  posted_by: string;
  posted_by_role: Role;
  business_date: string;
  posted_at: string;
}

export interface RepaymentResult {
  repayment: RepaymentView;
  outstanding_principal: Money;
  outstanding_interest: Money;
  dpd: number;
  bucket: Bucket;
  loan_state: LoanState;
  next_due_date: string | null;
  total_overdue: Money;
}

export interface DisburseRequest {
  funding_source: FundingSource;
  amount?: MoneyInput;
}

export interface DisbursementResult {
  disbursement: DisbursementView;
  loan_state: LoanState;
  application_state: ApplicationState;
}

export interface LoanPage {
  items: LoanSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface RepaymentPage {
  items: RepaymentView[];
  total: number;
  limit: number;
  offset: number;
}
