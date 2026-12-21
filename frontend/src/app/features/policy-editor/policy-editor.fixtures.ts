import type { PolicyProduct } from '../../core/models/policy.models';

export const PERSONAL: PolicyProduct = {
  code: 'PERSONAL',
  name: 'Personal Loan',
  min_monthly_income: '25000.00',
  min_age: 21,
  max_age: 58,
  min_amount: '50000.00',
  max_amount: '1500000.00',
  min_tenure_months: 12,
  max_tenure_months: 60,
  annual_rate: '13.50',
  auto_approve_score: 750,
  auto_reject_score: 600,
  required_documents: [{ document_type: 'ID_PROOF', label: 'ID proof' }],
};
