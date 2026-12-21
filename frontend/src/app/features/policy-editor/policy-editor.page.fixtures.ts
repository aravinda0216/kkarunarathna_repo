import type { PolicyVersionDetail } from '../../core/models/policy.models';
import { PERSONAL } from './policy-editor.fixtures';

export const PRODUCTS = [PERSONAL, { ...PERSONAL, code: 'VEHICLE', name: 'Vehicle Loan' }, { ...PERSONAL, code: 'EDUCATION', name: 'Education Loan' }];

export const SEED_ACTIVE: PolicyVersionDetail = {
  version: 1,
  status: 'ACTIVE',
  published_by: 'system',
  published_by_name: null,
  published_at: '2026-12-12T09:00:00Z',
  change_note: 'Initial policy',
  source: 'SEED',
  document: { schema_version: 1, products: PRODUCTS, reason_codes: [] },
};
