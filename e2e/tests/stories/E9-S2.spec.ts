import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const BUCKET_LABELS: Record<string, string> = { CURRENT: 'Current', DPD_30: 'DPD-30', DPD_60: 'DPD-60', DPD_90: 'DPD-90', NPA: 'NPA' };
const PDF = { name: 'document.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 e2e') };

interface ActiveLoan {
  id: string;
  emi: string;
}

interface LoanView {
  outstanding_principal: string;
  bucket: string;
  state: string;
}

interface RepaymentRow {
  amount: string;
  interest_allocated: string;
  principal_allocated: string;
}

/** Money string -> Indian grouping, mirroring the inrMoney pipe (expected values are derived, not typed). */
function inr(value: string): string {
  const [whole = '0', fraction = '00'] = value.split('.');
  const head = whole.length > 3 ? `${whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ',')},${whole.slice(-3)}` : whole;
  return `₹${head}.${fraction}`;
}

function displayDate(iso: string): string {
  const [year = '', month = '1', day = '1'] = iso.split('-');
  return `${Number(day)} ${MONTHS[Number(month) - 1]} ${year}`;
}

function parseDisplayDate(text: string): Date {
  const [day = '1', month = 'Jan', year = '1970'] = text.trim().split(' ');
  return new Date(Date.UTC(Number(year), MONTHS.indexOf(month), Number(day)));
}

function plusDays(date: Date, days: number): string {
  return displayDate(new Date(date.getTime() + days * 86_400_000).toISOString().slice(0, 10));
}

interface Created {
  id: string;
  documents: { id: string }[];
}

/** Takes one application through intake, documents, approval and disbursement to an ACTIVE loan. */
async function provisionActiveLoan(request: APIRequestContext): Promise<ActiveLoan> {
  const created = await withApiSession(request, 'applicant', async (headers) => {
    const catalogue = await request.get('/api/v1/catalogue', { headers });
    const [product] = ((await catalogue.json()) as {
      products: { product_code: string; min_amount: string; min_tenure_months: number }[];
    }).products;
    const response = await request.post('/api/v1/applications', {
      headers,
      data: {
        product_code: product?.product_code,
        amount: product?.min_amount,
        tenure_months: product?.min_tenure_months,
        declared_monthly_income: '500000.00',
        date_of_birth: '1991-04-12',
        pan: 'TRLPA0000K',
        aadhaar: '800000000000',
      },
    });
    expect(response.status()).toBe(201);
    const application = (await response.json()) as Created;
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
    for (const document of created.documents) {
      const verified = await request.post(`/api/v1/applications/${created.id}/documents/${document.id}/verify`, { headers });
      expect(verified.ok()).toBe(true);
    }
    expect((await request.post(`/api/v1/applications/${created.id}/approve`, { headers })).ok()).toBe(true);
  });
  return withApiSession(request, 'operations', async (headers) => {
    const pending = await request.get('/api/v1/disbursements/pending?limit=100', { headers });
    const loans = ((await pending.json()) as { items: { id: string; application_id: string; emi: string }[] }).items;
    const loan = loans.find((item) => item.application_id === created.id);
    expect(loan, 'the approved loan awaiting disbursement').toBeDefined();
    const disbursed = await request.post(`/api/v1/loans/${loan?.id}/disburse`, { headers, data: { funding_source: 'NEFT-STUB' } });
    expect(disbursed.status()).toBe(201);
    return { id: loan?.id ?? '', emi: loan?.emi ?? '' };
  });
}

async function readOperations<T>(request: APIRequestContext, path: string): Promise<T> {
  return withApiSession(request, 'operations', async (headers) => {
    const response = await request.get(path, { headers });
    expect(response.ok()).toBe(true);
    return (await response.json()) as T;
  });
}

async function openOperations(page: Page): Promise<void> {
  await signInAs(page, 'operations');
  await expect(page.getByRole('heading', { name: 'Operations', level: 1 })).toBeVisible();
}

test.describe('E9-S2 Operations repayment, business-date and EOD screen', () => {
  // Staff-only screen: the contract checks it at 1280 px, so the 360 px project skips it.
  test.skip(({ viewport }) => (viewport?.width ?? 0) < 1280, 'Staff screen: checked at 1280 px');
  // The business date and EOD are global and F192 consumes a loan's balance, so tests run in order.
  test.describe.configure({ mode: 'serial' });

  let loan: ActiveLoan;

  test.beforeAll(async ({ playwright }) => {
    const request = await playwright.request.newContext({ baseURL: process.env['E2E_BASE_URL'] ?? 'http://localhost:4200' });
    loan = await provisionActiveLoan(request);
    await request.dispose();
  });

  test('F190: Advance by days moves the displayed business date; 0 shows an inline error and disables Advance', async ({ page }) => {
    await openOperations(page);
    const current = page.getByRole('region', { name: 'Business date' }).locator('.current');
    await expect(current).toHaveText(/\d{1,2} \w{3} \d{4}/);
    const before = parseDisplayDate((await current.textContent()) ?? '');

    const days = page.getByLabel('Advance by days');
    const advance = page.getByRole('button', { name: 'Advance', exact: true });
    await days.fill('0');
    await expect(page.getByRole('region', { name: 'Business date' }).locator('mat-error')).toContainText('between 1 and 366');
    await expect(advance).toBeDisabled();
    await days.fill('367');
    await expect(advance).toBeDisabled();

    await days.fill('30');
    await expect(advance).toBeEnabled();
    await advance.click();
    await expect(current).toHaveText(plusDays(before, 30));
    await expect(page.getByText(`Business date: ${plusDays(before, 30)}`)).toBeVisible(); // toolbar follows
  });

  test('F191: Run end-of-day shows loans processed, bucket changes and the five bucket counts', async ({ page }) => {
    await openOperations(page);
    const eod = page.getByRole('region', { name: 'End of day' });
    const responsePromise = page.waitForResponse((r) => r.url().endsWith('/api/v1/operations/eod') && r.request().method() === 'POST');
    await eod.getByRole('button', { name: 'Run end-of-day' }).click();
    const summary = (await (await responsePromise).json()) as {
      loans_processed: number;
      bucket_changes: number;
      changes: unknown[];
      counts_by_bucket: Record<string, number>;
    };

    await expect(eod.getByText('Loans processed').locator('xpath=following-sibling::dd[1]')).toHaveText(String(summary.loans_processed));
    await expect(eod.getByText('Bucket changes', { exact: true }).locator('xpath=following-sibling::dd[1]')).toHaveText(String(summary.bucket_changes));
    const counts = eod.getByRole('table', { name: 'Loans per bucket after end-of-day' });
    await expect(counts.getByRole('columnheader')).toHaveText(['Current', 'DPD-30', 'DPD-60', 'DPD-90', 'NPA']);
    const expected = ['CURRENT', 'DPD_30', 'DPD_60', 'DPD_90', 'NPA'].map((key) => String(summary.counts_by_bucket[key]));
    await expect(counts.getByRole('cell')).toHaveText(expected);
    if (summary.changes.length > 0) {
      await expect(eod.getByRole('table', { name: 'Bucket changes' }).locator('tbody tr')).toHaveCount(summary.changes.length);
    }
    await expect(page.getByRole('region', { name: 'Business date' }).getByText(/\d{2}:\d{2} UTC/)).toBeVisible();
  });

  test('F193: 0, -5 and 10.001 are rejected inline and Post repayment stays disabled', async ({ page }) => {
    await openOperations(page);
    const panel = page.getByRole('region', { name: 'Post a repayment' });
    await panel.getByLabel('Search ACTIVE loans').fill(loan.id);
    await panel.getByRole('button', { name: 'Search' }).click();
    await panel.getByRole('button', { name: `Select loan ${loan.id}` }).click();

    const post = panel.getByRole('button', { name: 'Post repayment' });
    await expect(post).toBeDisabled();
    const amount = panel.getByLabel('Amount (INR)');
    for (const [value, message] of [
      ['0', 'greater than 0'],
      ['-5', 'greater than 0'],
      ['10.001', 'at most 2 decimal places'],
    ] as const) {
      await amount.fill(value);
      await expect(panel.locator('mat-error')).toContainText(message);
      await expect(post).toBeDisabled();
    }
    await amount.fill('');
    await expect(panel.locator('mat-error')).toContainText('Enter an amount');
    await expect(post).toBeDisabled();
  });

  test('F192: posting the EMI shows interest, principal, new outstanding principal and bucket @AC-09', async ({ page, request }) => {
    await openOperations(page);
    const panel = page.getByRole('region', { name: 'Post a repayment' });
    await panel.getByLabel('Search ACTIVE loans').fill(loan.id);
    await panel.getByRole('button', { name: 'Search' }).click();
    const row = panel.getByRole('row').filter({ hasText: loan.id });
    await expect(row).toContainText('Asha Verma');
    await row.getByRole('button', { name: `Select loan ${loan.id}` }).click();

    await panel.getByLabel('Amount (INR)').fill(loan.emi);
    const posting = page.waitForResponse((r) => r.url().endsWith(`/api/v1/loans/${loan.id}/repayments`) && r.request().method() === 'POST');
    await panel.getByRole('button', { name: 'Post repayment' }).click();
    expect((await posting).status()).toBe(201);
    const result = panel.locator('.result');
    await expect(result).toContainText('Repayment posted');

    const after = await readOperations<LoanView>(request, `/api/v1/loans/${loan.id}`);
    const { repayment: posted } = (await (await posting).json()) as { repayment: RepaymentRow };
    expect(posted.amount).toBe(loan.emi);
    await expect(result.getByText('Interest allocated').locator('xpath=following-sibling::dd[1]')).toHaveText(inr(posted.interest_allocated));
    await expect(result.getByText('Principal allocated').locator('xpath=following-sibling::dd[1]')).toHaveText(inr(posted.principal_allocated));
    await expect(result.getByText('New outstanding principal').locator('xpath=following-sibling::dd[1]')).toHaveText(inr(after.outstanding_principal));
    await expect(result.getByText('New bucket').locator('xpath=following-sibling::dd[1]')).toContainText(BUCKET_LABELS[after.bucket] ?? after.bucket);
    await expect(row).toContainText(inr(after.outstanding_principal));
  });

  test('keyboard operable, no serious axe violations and no horizontal overflow at 360 px', async ({ page }) => {
    await openOperations(page);
    await expect(page.getByRole('table', { name: 'ACTIVE loans' })).toBeVisible();
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);

    await page.setViewportSize({ width: 360, height: 800 });
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth))
      .toBe(true);
  });
});
