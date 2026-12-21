import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

interface PendingLoan {
  id: string;
  application_id: string;
  applicant_name: string;
  product_name: string;
  approved_amount: string;
  approved_on: string;
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** Money string -> Indian grouping, mirroring the inrMoney pipe (the expected value is derived, not hard-coded). */
function inr(value: string): string {
  const [whole = '0', fraction = '00'] = value.split('.');
  const head = whole.length > 3 ? `${whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ',')},${whole.slice(-3)}` : whole;
  return `₹${head}.${fraction}`;
}

function displayDate(iso: string): string {
  const [year = '', month = '1', day = '1'] = iso.split('-');
  return `${Number(day)} ${MONTHS[Number(month) - 1]} ${year}`;
}

const PDF = { name: 'document.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 e2e') };
const MIN_PENDING = 2; // F188 consumes one loan; the other tests only read

interface Created {
  id: string;
  documents: { id: string }[];
}

/** Takes one application through intake, upload and verification to an APPROVED loan awaiting disbursement. */
async function approveOneLoan(request: APIRequestContext): Promise<void> {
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
      const verified = await request.post(
        `/api/v1/applications/${created.id}/documents/${document.id}/verify`,
        { headers },
      );
      expect(verified.ok()).toBe(true);
    }
    const approved = await request.post(`/api/v1/applications/${created.id}/approve`, { headers });
    expect(approved.ok()).toBe(true);
  });
}

async function pendingLoans(request: APIRequestContext): Promise<PendingLoan[]> {
  return withApiSession(request, 'operations', async (headers) => {
    const response = await request.get('/api/v1/disbursements/pending?limit=50', { headers });
    expect(response.ok()).toBe(true);
    return ((await response.json()) as { items: PendingLoan[] }).items;
  });
}

function rowFor(page: Page, loanId: string): Locator {
  return page.getByRole('row').filter({ hasText: loanId });
}

test.describe('E9-S1 Operations Disbursement screen', () => {
  // Staff-only screen: the contract checks it at 1280 px, so the 360 px project skips it.
  test.skip(({ viewport }) => (viewport?.width ?? 0) < 1280, 'Staff screen: checked at 1280 px');
  // F188 consumes a pending loan, so the tests share state and run in order.
  test.describe.configure({ mode: 'serial' });

  let pending: PendingLoan[];

  test.beforeEach(async ({ page, request }) => {
    pending = await pendingLoans(request);
    for (let have = pending.length; have < MIN_PENDING; have += 1) {
      await approveOneLoan(request);
    }
    pending = await pendingLoans(request);
    expect(pending.length, 'an APPROVED loan awaiting disbursement').toBeGreaterThan(0);
    await signInAs(page, 'operations');
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Disbursements' }).click();
    await expect(page.getByRole('heading', { name: 'Disbursements', level: 1 })).toBeVisible();
    await expect(page.getByRole('row')).toHaveCount(pending.length + 1); // + header row
  });

  test('F186: lists APPROVED loans with applicant, product, amount in rupees and approval date', async ({ page }) => {
    for (const loan of pending) {
      const row = rowFor(page, loan.id);
      await expect(row).toContainText(loan.applicant_name);
      await expect(row).toContainText(loan.product_name);
      await expect(row).toContainText(inr(loan.approved_amount));
      await expect(row).toContainText(displayDate(loan.approved_on));
      await expect(row.getByRole('button', { name: `Disburse loan ${loan.id}` })).toBeVisible();
    }
  });

  test('F187: the dialog requires a funding source and shows the approved amount read-only', async ({ page }) => {
    const loan = pending[0] as PendingLoan;
    await rowFor(page, loan.id).getByRole('button', { name: `Disburse loan ${loan.id}` }).click();
    const dialog = page.getByRole('dialog', { name: new RegExp(`Disburse loan ${loan.id}`) });
    await expect(dialog).toBeVisible();

    const amount = dialog.getByLabel(/Release amount/);
    await expect(amount).toHaveValue(inr(loan.approved_amount));
    await expect(amount).toHaveAttribute('readonly');

    const funding = dialog.getByLabel('Funding source');
    await expect(funding.locator('option')).toHaveText(['Choose a funding source', 'NEFT-STUB', 'RTGS-STUB', 'IMPS-STUB']);

    await dialog.getByRole('button', { name: 'Confirm disbursement' }).click();
    await expect(dialog.locator('mat-error')).toHaveText('Choose a funding source');
    await expect(dialog).toBeVisible();
    await dialog.getByRole('button', { name: 'Cancel' }).click();
    await expect(dialog).toBeHidden();
    await expect(rowFor(page, loan.id)).toBeVisible();
  });

  test('F189: keyboard operable, focus returns to the trigger, no serious axe violations at 1280 px', async ({ page }) => {
    const loan = pending[0] as PendingLoan;
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);

    const trigger = rowFor(page, loan.id).getByRole('button', { name: `Disburse loan ${loan.id}` });
    await trigger.focus();
    await page.keyboard.press('Enter');
    const dialog = page.getByRole('dialog', { name: new RegExp(`Disburse loan ${loan.id}`) });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByLabel('Funding source')).toBeFocused();
    await page.keyboard.press('N'); // type-ahead picks NEFT-STUB with the list closed
    await expect(dialog.getByLabel('Funding source')).toHaveValue('NEFT-STUB');
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);

    await page.keyboard.press('Tab');
    await expect(dialog.getByRole('button', { name: 'Cancel' })).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(dialog.getByRole('button', { name: 'Confirm disbursement' })).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await expect(trigger).toBeFocused();
  });

  test('F188: confirming shows the synthetic reference in a snackbar and removes the loan @AC-08', async ({ page, request }) => {
    const loan = pending[0] as PendingLoan;
    await rowFor(page, loan.id).getByRole('button', { name: `Disburse loan ${loan.id}` }).click();
    const dialog = page.getByRole('dialog', { name: new RegExp(`Disburse loan ${loan.id}`) });
    await dialog.getByLabel('Funding source').selectOption('NEFT-STUB');
    await dialog.getByRole('button', { name: 'Confirm disbursement' }).click();

    await expect(dialog).toBeHidden();
    await expect(page.getByText(new RegExp(`Disbursed ${loan.id}\\. Reference NEFT-STUB-\\d+`))).toBeVisible();
    await expect(rowFor(page, loan.id)).toHaveCount(0);
    expect((await pendingLoans(request)).map((item) => item.id)).not.toContain(loan.id);
  });
});
