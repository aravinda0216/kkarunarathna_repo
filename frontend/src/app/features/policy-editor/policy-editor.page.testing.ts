import type { PolicyProduct, PolicyVersionDetail } from '../../core/models/policy.models';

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
export const PRODUCTS = [PERSONAL, { ...PERSONAL, code: 'VEHICLE', name: 'Vehicle Loan' }, { ...PERSONAL, code: 'EDUCATION', name: 'Education Loan' }];

export const ACTIVE: PolicyVersionDetail = {
  version: 1,
  status: 'ACTIVE',
  published_by: 'system',
  published_by_name: null,
  published_at: '2026-12-12T09:00:00Z',
  change_note: 'Initial policy',
  source: 'SEED',
  document: { schema_version: 1, products: PRODUCTS, reason_codes: [] },
};
