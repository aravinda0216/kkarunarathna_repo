import type { ApplicationDetail, DocumentView } from '../../../core/models/application.models';
import type { MeView } from '../../../core/models/auth.models';
import type { Catalogue } from '../../../core/models/catalogue.models';
import type { DocumentStatus } from '../../../core/models/enums';

/** Shared test data for the applicant Apply and Track specs. */
export const CATALOGUE: Catalogue = {
  policy_version: 1,
  products: [
    {
      product_code: 'PERSONAL',
      product_name: 'Personal Loan',
      min_monthly_income: '25000.00',
      min_age: 21,
      max_age: 60,
      min_amount: '50000.00',
      max_amount: '1500000.00',
      min_tenure_months: 12,
      max_tenure_months: 60,
      annual_rate: '13.50',
      required_documents: [
        { document_type: 'ID_PROOF', label: 'ID proof' },
        { document_type: 'ADDRESS_PROOF', label: 'Address proof' },
      ],
    },
    {
      product_code: 'VEHICLE',
      product_name: 'Vehicle Loan',
      min_monthly_income: '20000.00',
      min_age: 21,
      max_age: 65,
      min_amount: '100000.00',
      max_amount: '2500000.00',
      min_tenure_months: 12,
      max_tenure_months: 84,
      annual_rate: '9.50',
      required_documents: [{ document_type: 'ID_PROOF', label: 'ID proof' }],
    },
  ],
};

export const ME: MeView = {
  id: 'u-applicant-1',
  display_name: 'Asha Verma',
  role: 'APPLICANT',
  profile: {
    full_name: 'Asha Verma',
    date_of_birth: '1991-04-12',
    declared_monthly_income: '85000.00',
    pan_masked: 'XXXXX0000X',
    aadhaar_masked: 'XXXX XXXX 0000',
  },
};

export function doc(
  id: string,
  label: string,
  status: DocumentStatus,
  rejectionReason: string | null = null,
): DocumentView {
  return {
    id,
    application_id: 'APP-000021',
    document_type: label.toUpperCase().replace(/ /g, '_'),
    label,
    position: 1,
    status,
    filename: status === 'PENDING' ? null : `${id}.pdf`,
    content_type: status === 'PENDING' ? null : 'application/pdf',
    size_bytes: status === 'PENDING' ? null : 204800,
    uploaded_at: status === 'PENDING' ? null : '2026-12-07T11:05:00Z',
    rejection_reason: rejectionReason,
    reviewed_by: null,
    reviewed_at: null,
  };
}

export function detail(overrides: Partial<ApplicationDetail> = {}): ApplicationDetail {
  return {
    id: 'APP-000021',
    applicant_id: 'u-applicant-1',
    applicant_name: 'Asha Verma',
    product_code: 'PERSONAL',
    product_name: 'Personal Loan',
    amount: '1500000.00',
    tenure_months: 36,
    state: 'DOCS_PENDING',
    policy_version: 1,
    latest_outcome: 'AUTO_APPROVE',
    score: 780,
    document_counts: { pending: 2, uploaded: 0, verified: 0, rejected: 0, total: 2 },
    submitted_at: '2026-12-07T10:42:00Z',
    updated_at: '2026-12-07T10:42:00Z',
    annual_rate: '13.50',
    declared_monthly_income: '85000.00',
    date_of_birth: '1991-04-12',
    pan_masked: 'XXXXX0000X',
    aadhaar_masked: 'XXXX XXXX 0000',
    submitted_business_date: '2026-12-07',
    bureau_flags: null,
    decision: {
      id: 'DEC-1',
      outcome: 'AUTO_APPROVE',
      reason_codes: [
        {
          code: 'A-OK-01',
          customer_message: 'Good news: your application meets our lending criteria.',
          internal_description: 'INTERNAL: score above approve cut-off',
        },
      ],
      customer_messages: ['Good news: your application meets our lending criteria.'],
      policy_version: 1,
      decided_by: 'system',
      decided_by_role: null,
      comment: null,
      decided_at: '2026-12-07T10:42:01Z',
      business_date: '2026-12-07',
    },
    decisions: [],
    documents: [doc('DOC-1', 'ID proof', 'PENDING'), doc('DOC-2', 'Address proof', 'PENDING')],
    timeline: [
      { from_state: null, to_state: 'SUBMITTED', business_date: '2026-12-07', changed_at: '2026-12-07T10:42:00Z' },
      { from_state: 'SUBMITTED', to_state: 'SCORED', business_date: '2026-12-07', changed_at: '2026-12-07T10:42:01Z' },
      { from_state: 'SCORED', to_state: 'DOCS_PENDING', business_date: '2026-12-07', changed_at: '2026-12-07T10:42:02Z' },
    ],
    loan_id: null,
    override: null,
    ...overrides,
  };
}

/** Spec helper: unwraps a lookup that must succeed (avoids non-null assertions). */
export function must<T>(value: T | null | undefined): T {
  if (value === null || value === undefined) {
    throw new Error('Expected value to be present');
  }
  return value;
}
