import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

interface Product {
  product_code: string;
  product_name: string;
  min_amount: string;
  min_tenure_months: number;
  required_documents: { document_type: string; label: string }[];
}

interface DocumentRow {
  id: string;
  label: string;
  status: string;
}

interface ApplicationRecord {
  id: string;
  product_name: string;
  amount: string;
  state: string;
  decision: { customer_messages: string[]; reason_codes: { customer_message: string }[] };
  documents: DocumentRow[];
}

// Seeded applicant 1 (backend/seed/users.json): identity numbers are checked against the profile.
const PAN = 'TRLPA0000K';
const AADHAAR = '800000000000';
const REJECTION_REASON = 'The scan is blurred. Please upload a clear copy.';
const PDF = { name: 'document.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 e2e') };

/** '123456.00' -> '₹1,23,456.00' (Indian grouping), computed independently of the app's pipe. */
function inr(value: string): string {
  const [whole = '0', fraction = '00'] = value.split('.');
  const head = whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ',');
  return `₹${whole.length > 3 ? `${head},${whole.slice(-3)}` : whole}.${fraction}`;
}

/**
 * Submits an application as the applicant, uploads every document, then has the underwriter
 * reject the first one, leaving the application in DOCS_PENDING with exactly one REJECTED row.
 * The amount is unique per call so the list row can be found by its money text.
 */
async function applicationWithRejectedDocument(request: APIRequestContext): Promise<ApplicationRecord> {
  const unique = 1000 + Math.floor(Math.random() * 8000);
  const created = await withApiSession(request, 'applicant', async (headers) => {
    const catalogue = await request.get('/api/v1/catalogue', { headers });
    const [product] = ((await catalogue.json()) as { products: Product[] }).products;
    expect(product).toBeDefined();
    const response = await request.post('/api/v1/applications', {
      headers,
      data: {
        product_code: product?.product_code,
        amount: `${Number((product?.min_amount ?? '50000').split('.')[0]) + unique}.00`,
        tenure_months: product?.min_tenure_months,
        declared_monthly_income: '500000.00',
        date_of_birth: '1991-04-12',
        pan: PAN,
        aadhaar: AADHAAR,
      },
    });
    expect(response.status()).toBe(201);
    const application = (await response.json()) as ApplicationRecord;
    expect(application.documents.length, 'seed policy lists required documents').toBeGreaterThan(0);
    for (const document of application.documents) {
      const upload = await request.post(
        `/api/v1/applications/${application.id}/documents/${document.id}/upload`,
        { headers, multipart: { file: PDF } },
      );
      expect(upload.ok()).toBe(true);
    }
    return application;
  });
  await withApiSession(request, 'underwriter', async (headers) => {
    const first = created.documents[0] as DocumentRow;
    const reject = await request.post(
      `/api/v1/applications/${created.id}/documents/${first.id}/reject`,
      { headers, data: { reason: REJECTION_REASON } },
    );
    expect(reject.ok()).toBe(true);
    const reupload = await request.post(`/api/v1/applications/${created.id}/request-reupload`, {
      headers,
      data: {},
    });
    expect(reupload.ok()).toBe(true);
  });
  return withApiSession(request, 'applicant', async (headers) => {
    const response = await request.get(`/api/v1/applications/${created.id}`, { headers });
    const record = (await response.json()) as ApplicationRecord;
    expect(record.state).toBe('DOCS_PENDING');
    return record;
  });
}

async function openApplication(page: Page, application: ApplicationRecord): Promise<void> {
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Track' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'My applications' })).toBeVisible();
  const row = page.getByRole('button').filter({ hasText: inr(application.amount) });
  await row.click();
  await expect(page).toHaveURL(`/track/${application.id}`);
  await expect(page.getByRole('heading', { level: 2, name: new RegExp(application.id) })).toBeVisible();
}

async function expectAccessibleWithoutOverflow(page: Page): Promise<void> {
  await settleAnimations(page);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
  await expectNoSeriousA11yViolations(page);
}

test.describe('E6-S4 applicant Track screen', () => {
  let application: ApplicationRecord;
  let rejected: DocumentRow;

  test.beforeEach(async ({ page, request }) => {
    application = await applicationWithRejectedDocument(request);
    rejected = application.documents[0] as DocumentRow;
    await signInAs(page, 'applicant');
    await openApplication(page, application);
  });

  test('F139: lists applications and shows a timeline of the states passed through', async ({ page }) => {
    const row = page.getByRole('button').filter({ hasText: inr(application.amount) });
    await expect(row).toContainText(application.product_name);
    await expect(row).toContainText('Documents pending');
    await expect(row).toContainText(/\d{1,2} [A-Z][a-z]{2} \d{4}/);
    await expect(row).toHaveAttribute('aria-current', 'true');

    const timeline = page.getByRole('list', { name: 'Application status timeline' });
    await expect(timeline).toBeVisible();
    await expect(timeline.getByRole('listitem').first()).toContainText('Submitted');
    await expect(timeline.locator('[aria-current="step"]')).toContainText('Documents pending');
  });

  test('F140: the decision shows customer messages and no internal descriptions', async ({ page }) => {
    const decision = page.getByRole('region', { name: 'Decision' });
    for (const reason of application.decision.reason_codes) {
      await expect(decision).toContainText(reason.customer_message);
    }
    await expect(decision).not.toContainText(/internal/i);
  });

  test('F141: documents show status text and icon; the rejected one shows its reason and Re-upload', async ({ page }) => {
    const rows = page.locator('li.doc');
    await expect(rows).toHaveCount(application.documents.length);
    for (const row of await rows.all()) {
      await expect(row.locator('mat-icon').first()).toBeVisible();
      await expect(row.locator('.chip-text')).toHaveText(/^(Pending|Uploaded|Verified|Rejected)$/);
    }
    const target = rows.filter({ hasText: rejected.label });
    await expect(target.locator('.chip-text')).toHaveText('Rejected');
    await expect(target).toContainText(REJECTION_REASON);
    await expect(target.getByRole('button', { name: 'Re-upload', exact: false })).toBeVisible();
    await expect(page.getByRole('button', { name: /^Re-upload / })).toHaveCount(1);
  });

  test('F142: re-uploading the last rejected document makes it Uploaded and leaves DOCS_PENDING', async ({ page }) => {
    // The state chip sits in the detail header; the timeline keeps DOCS_PENDING in its history.
    const stateChip = page.locator('.head tl-status-chip .chip-text');
    await expect(stateChip).toHaveText('Documents pending');

    await page.getByLabel(`Choose file for ${rejected.label}`).setInputFiles(PDF);

    const target = page.locator('li.doc').filter({ hasText: rejected.label });
    await expect(target.locator('.chip-text')).toHaveText('Uploaded');
    await expect(stateChip).not.toHaveText('Documents pending');
    await expect(page.getByRole('button', { name: /^Re-upload / })).toHaveCount(0);
    await expect(page.getByText('Action needed')).toHaveCount(0);
  });

  test('F143: no horizontal scroll and no serious axe violations on the list and the detail', async ({ page }) => {
    await expectAccessibleWithoutOverflow(page);
    await page.getByLabel(`Choose file for ${rejected.label}`).setInputFiles(PDF);
    await expect(page.locator('li.doc').filter({ hasText: rejected.label }).locator('.chip-text')).toHaveText('Uploaded');
    await expectAccessibleWithoutOverflow(page);
  });
});
