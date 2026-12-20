import { expect, type APIRequestContext } from '@playwright/test';
import { withApiSession } from './auth.fixture';

export interface ReasonCode {
  code: string;
  internal_description: string | null;
}

export interface DocumentRow {
  id: string;
  label: string;
  status: string;
}

export interface Detail {
  id: string;
  applicant_name: string;
  product_name: string;
  amount: string;
  state: string;
  score: number | null;
  policy_version: number;
  pan_masked: string;
  bureau_flags: { prior_default: boolean; recent_delinquency: boolean; high_existing_emi: boolean } | null;
  decision: { reason_codes: ReasonCode[] };
  documents: DocumentRow[];
}

export interface QueueItem {
  id: string;
  applicant_name: string;
  product_name: string;
  state: string;
  score: number | null;
  submitted_at: string;
  document_counts: { verified: number; total: number };
}

const QUEUE_PAGE_SIZE = 50;
const PDF = { name: 'document.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 e2e') };
export const MASKED_PAN = /^XXXXX\d{4}X$/;

/**
 * Submits a MANUAL_REVIEW application as the seeded applicant (income and amount chosen to fall
 * in the grey zone) and uploads every document, so each starts as Uploaded.
 */
export async function manualReviewApplication(request: APIRequestContext): Promise<Detail> {
  return withApiSession(request, 'applicant', async (headers) => {
    const response = await request.post('/api/v1/applications', {
      headers,
      data: {
        product_code: 'PERSONAL',
        amount: '250000.00',
        tenure_months: 24,
        declared_monthly_income: '45000.00',
        date_of_birth: '1991-04-12',
        pan: 'TRLPA0000K',
        aadhaar: '800000000000',
      },
    });
    expect(response.status()).toBe(201);
    const created = (await response.json()) as Detail;
    expect(created.state, 'grey-zone application').toBe('MANUAL_REVIEW');
    for (const document of created.documents) {
      const upload = await request.post(
        `/api/v1/applications/${created.id}/documents/${document.id}/upload`,
        { headers, multipart: { file: PDF } },
      );
      expect(upload.ok()).toBe(true);
    }
    const detail = await request.get(`/api/v1/applications/${created.id}`, { headers });
    return (await detail.json()) as Detail;
  });
}

/** The underwriter's view of the application: bureau flags are only exposed to staff. */
export async function underwriterView(request: APIRequestContext, application: Detail): Promise<Detail> {
  return withApiSession(request, 'underwriter', async (headers) => {
    const response = await request.get(`/api/v1/applications/${application.id}`, { headers });
    expect(response.ok()).toBe(true);
    return (await response.json()) as Detail;
  });
}

export async function verifyAll(request: APIRequestContext, application: Detail, except: number): Promise<void> {
  await withApiSession(request, 'underwriter', async (headers) => {
    for (const document of application.documents.slice(0, application.documents.length - except)) {
      const verified = await request.post(
        `/api/v1/applications/${application.id}/documents/${document.id}/verify`,
        { headers },
      );
      expect(verified.ok()).toBe(true);
    }
  });
}

export async function queueFromApi(request: APIRequestContext): Promise<QueueItem[]> {
  return withApiSession(request, 'underwriter', async (headers) => {
    const response = await request.get(`/api/v1/underwriting/queue?limit=${QUEUE_PAGE_SIZE}`, { headers });
    expect(response.ok()).toBe(true);
    return ((await response.json()) as { items: QueueItem[] }).items;
  });
}
