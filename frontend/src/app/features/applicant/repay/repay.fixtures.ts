import type {
  InstalmentView,
  LoanSummary,
  RepaymentResult,
  ScheduleView,
} from '../../../core/models/loan.models';

export const LOAN_ID = 'LN-000004';
export const CLOSED_LOAN_ID = 'LN-000002';

export function loanSummary(overrides: Partial<LoanSummary> = {}): LoanSummary {
  return {
    id: LOAN_ID,
    application_id: 'APP-000004',
    applicant_id: 'u-applicant-1',
    applicant_name: 'Asha Verma',
    product_code: 'EDU',
    product_name: 'Education Loan',
    approved_amount: '400000.00',
    annual_rate: '10.50',
    tenure_months: 3,
    emi: '136000.00',
    outstanding_principal: '325000.00',
    outstanding_interest: '2000.00',
    dpd: 30,
    bucket: 'DPD_30',
    state: 'ACTIVE',
    approved_on: '2026-09-20',
    disbursed_on: '2026-09-29',
    next_due_date: '2026-11-29',
    total_overdue: '137500.00',
    ...overrides,
  };
}

export const INSTALMENTS: InstalmentView[] = [
  {
    instalment_no: 1,
    due_date: '2026-10-29',
    opening_balance: '400000.00',
    emi: '136000.00',
    principal: '132500.00',
    interest: '3500.00',
    closing_balance: '267500.00',
    interest_paid: '3500.00',
    principal_paid: '132500.00',
    payment_status: 'PAID',
    overdue: false,
  },
  {
    instalment_no: 2,
    due_date: '2026-11-29',
    opening_balance: '267500.00',
    emi: '136000.00',
    principal: '133600.00',
    interest: '2400.00',
    closing_balance: '133900.00',
    interest_paid: '400.00',
    principal_paid: '0.00',
    payment_status: 'PARTIALLY_PAID',
    overdue: true,
  },
  {
    instalment_no: 3,
    due_date: '2027-12-29',
    opening_balance: '133900.00',
    emi: '135100.00',
    principal: '133900.00',
    interest: '1200.00',
    closing_balance: '0.00',
    interest_paid: '0.00',
    principal_paid: '0.00',
    payment_status: 'UNPAID',
    overdue: false,
  },
];

export function scheduleOf(loanId = LOAN_ID, instalments = INSTALMENTS): ScheduleView {
  return {
    loan_id: loanId,
    approved_amount: '400000.00',
    annual_rate: '10.50',
    tenure_months: instalments.length,
    emi: '136000.00',
    total_principal: '400000.00',
    total_interest: '7100.00',
    total_payable: '407100.00',
    instalments,
  };
}

export function repaymentResult(overrides: Partial<RepaymentResult> = {}): RepaymentResult {
  return {
    repayment: {
      id: 'RP-000001',
      loan_id: LOAN_ID,
      amount: '137500.00',
      interest_allocated: '2000.00',
      principal_allocated: '133600.00',
      excess_to_principal: '1900.00',
      posted_by: 'u-applicant-1',
      posted_by_role: 'APPLICANT',
      business_date: '2026-12-20',
      posted_at: '2026-12-20T10:00:00Z',
    },
    outstanding_principal: '189500.00',
    outstanding_interest: '0.00',
    dpd: 0,
    bucket: 'CURRENT',
    loan_state: 'ACTIVE',
    next_due_date: '2027-12-29',
    total_overdue: '0.00',
    ...overrides,
  };
}
