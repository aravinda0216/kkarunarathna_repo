import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

interface Loan {
  id: string;
  application_id: string;
  product_name: string;
  tenure_months: number;
  emi: string;
  outstanding_principal: string;
  next_due_date: string | null;
  total_overdue: string;
  bucket: string;
  state: string;
}

interface Instalment {
  instalment_no: number;
  due_date: string;
  emi: string;
  principal: string;
  interest: string;
  closing_balance: string;
  payment_status: string;
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const BUCKET_TEXT: Record<string, string> = { CURRENT: 'Current', DPD_30: 'DPD-30', DPD_60: 'DPD-60', DPD_90: 'DPD-90', NPA: 'NPA' };
const STATUS_TEXT: Record<string, string> = { PAID: 'Paid', PARTIALLY_PAID: 'Partly paid', UNPAID: 'Unpaid' };
const PDF = { name: 'document.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 e2e') };

/** Money string -> Indian grouping, computed independently of the app's pipe. */
function inr(value: string): string {
  const [whole = '0', fraction = '00'] = value.split('.');
  const head = whole.length > 3 ? `${whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ',')},${whole.slice(-3)}` : whole;
  return `₹${head}.${fraction}`;
}

function displayDate(iso: string): string {
  const [year = '', month = '1', day = '1'] = iso.split('-');
  return `${Number(day)} ${MONTHS[Number(month) - 1]} ${year}`;
}

/** Takes a fresh application through approval and disbursement; returns the applicant's new ACTIVE loan. */
async function provisionActiveLoan(request: APIRequestContext): Promise<Loan> {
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
    const application = (await response.json()) as { id: string; documents: { id: string }[] };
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
      const verified = await request.post(
        `/api/v1/applications/${created.id}/documents/${document.id}/verify`,
        { headers },
      );
      expect(verified.ok()).toBe(true);
    }
    const approved = await request.post(`/api/v1/applications/${created.id}/approve`, { headers });
    expect(approved.ok()).toBe(true);
  });
  const pending = await withApiSession(request, 'operations', async (headers) => {
    const response = await request.get('/api/v1/disbursements/pending?limit=100', { headers });
    return ((await response.json()) as { items: Loan[] }).items.find((l) => l.application_id === created.id);
  });
  expect(pending, 'the approved loan awaits disbursement').toBeDefined();
  await withApiSession(request, 'operations', async (headers) => {
    const response = await request.post(`/api/v1/loans/${pending?.id}/disburse`, {
      headers,
      data: { funding_source: 'NEFT-STUB' },
    });
    expect(response.ok()).toBe(true);
  });
  return loanById(request, pending?.id ?? '');
}

async function loanById(request: APIRequestContext, loanId: string): Promise<Loan> {
  return withApiSession(request, 'applicant', async (headers) => {
    const response = await request.get(`/api/v1/loans/${loanId}`, { headers });
    expect(response.ok()).toBe(true);
    return (await response.json()) as Loan;
  });
}

async function scheduleOf(request: APIRequestContext, loanId: string): Promise<Instalment[]> {
  return withApiSession(request, 'applicant', async (headers) => {
    const response = await request.get(`/api/v1/loans/${loanId}/schedule`, { headers });
    return ((await response.json()) as { instalments: Instalment[] }).instalments;
  });
}

function summary(page: Page): Locator {
  return page.locator('tl-loan-summary-card');
}

async function overflow(page: Page): Promise<number> {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

test.describe('E9-S3 applicant Repay screen', () => {
  // Every test provisions its own loan through intake, verification, approval and disbursement.
  test.describe.configure({ timeout: 90_000 });
  let loan: Loan;

  test.beforeEach(async ({ page, request }) => {
    loan = await provisionActiveLoan(request);
    await signInAs(page, 'applicant');
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Repay' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'My loans' })).toBeVisible();
    await page.locator('.loan-button').filter({ hasText: loan.id }).click();
    await expect(summary(page).getByRole('heading', { level: 2 })).toContainText(loan.id);
  });

  test('F194: shows EMI, outstanding principal, next due date, total overdue and the bucket as text', async ({ page }) => {
    const card = summary(page);
    await expect(card.locator('[data-field="emi"]')).toHaveText(inr(loan.emi));
    await expect(card.locator('[data-field="outstanding_principal"]')).toHaveText(inr(loan.outstanding_principal));
    await expect(card.locator('[data-field="next_due_date"]')).toHaveText(displayDate(loan.next_due_date ?? ''));
    await expect(card.locator('[data-field="total_overdue"]')).toHaveText(inr(loan.total_overdue));
    await expect(card.locator('[data-field="bucket"] .chip-text')).toHaveText(BUCKET_TEXT[loan.bucket] ?? '');
  });

  test('F195: the schedule lists every instalment with rupee amounts and a status in words', async ({ page, request }) => {
    const instalments = await scheduleOf(request, loan.id);
    expect(instalments).toHaveLength(loan.tenure_months);
    const rows = page.locator('tl-schedule-table tbody tr');
    await expect(rows).toHaveCount(instalments.length);
    for (const [index, instalment] of instalments.entries()) {
      const row = rows.nth(index);
      await expect(row).toContainText(displayDate(instalment.due_date));
      for (const amount of [instalment.emi, instalment.principal, instalment.interest, instalment.closing_balance]) {
        await expect(row).toContainText(inr(amount));
      }
      await expect(row.locator('.chip-text').first()).toHaveText(STATUS_TEXT[instalment.payment_status] ?? '');
    }
  });

  test('F196: invalid amounts show inline errors and post nothing', async ({ page, request }) => {
    const amount = page.getByLabel(/Amount to pay/);
    const cases: [string, string][] = [
      ['', 'Enter an amount'],
      ['0', 'Amount must be greater than 0'],
      ['-10', 'Amount must be greater than 0'],
      ['10.123', 'Use at most 2 decimal places'],
    ];
    for (const [text, message] of cases) {
      await amount.fill(text);
      await page.getByRole('button', { name: 'Pay now' }).click();
      await expect(page.locator('mat-error')).toHaveText(message);
    }
    await expect(page.locator('.allocation')).toHaveCount(0);
    expect((await loanById(request, loan.id)).outstanding_principal).toBe(loan.outstanding_principal);
  });

  test('F196: paying one EMI shows the allocation and refreshes outstanding principal and bucket @AC-09', async ({ page, request }) => {
    await page.getByLabel(/Amount to pay/).fill(loan.emi);
    await page.getByRole('button', { name: 'Pay now' }).click();

    const allocation = page.getByRole('status').filter({ hasText: 'Payment received' });
    await expect(allocation).toBeVisible();
    await expect(allocation).toContainText(inr(loan.emi));

    const after = await loanById(request, loan.id);
    expect(after.outstanding_principal).not.toBe(loan.outstanding_principal);
    await expect(summary(page).locator('[data-field="outstanding_principal"]')).toHaveText(inr(after.outstanding_principal));
    await expect(summary(page).locator('[data-field="bucket"] .chip-text')).toHaveText(BUCKET_TEXT[after.bucket] ?? '');
    await expect(allocation).toContainText(inr(after.outstanding_principal));
    await expect(page.getByLabel(/Amount to pay/)).toHaveValue('');
  });

  test('F197: no page-level horizontal scroll, the schedule scrolls in its own region, no serious axe violations', async ({ page, viewport }) => {
    await settleAnimations(page);
    expect(await overflow(page)).toBeLessThanOrEqual(0);
    const region = page.getByRole('region', { name: 'Repayment schedule table' });
    await expect(region).toBeVisible();
    if ((viewport?.width ?? 0) <= 400) {
      const scrolls = await region.evaluate((el) => el.scrollWidth > el.clientWidth);
      expect(scrolls, 'the schedule table scrolls inside its container at 360 px').toBe(true);
    }
    await expectNoSeriousA11yViolations(page);

    await page.getByLabel(/Amount to pay/).fill('0');
    await page.getByRole('button', { name: 'Pay now' }).click();
    await expect(page.locator('mat-error')).toBeVisible();
    await settleAnimations(page);
    expect(await overflow(page)).toBeLessThanOrEqual(0);
    await expectNoSeriousA11yViolations(page);
  });
});
