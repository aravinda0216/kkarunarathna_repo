import { expect, test, type Page } from '@playwright/test';
import { withApiSession } from '../../fixtures/auth.fixture';
import {
  PDF,
  catalogueProduct,
  chooseProduct,
  expandPanel,
  fillApplication,
  openAs,
  pendingLoanId,
  provisionActiveLoan,
  receiptId,
  scanScreen,
} from '../../fixtures/journey.fixture';

const INCOME_MESSAGE = 'Your monthly income is below the minimum required for this product.';

interface PolicyHead {
  version: number;
}

interface EodSummary {
  changes: { loan_id: string; from_bucket: string; to_bucket: string }[];
}

/** The navigation link of the current role's shell. */
async function navigate(page: Page, link: string): Promise<void> {
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: link }).click();
}

/** Loans in the NPA bucket as the admin portfolio's data table shows them. */
async function npaCount(page: Page): Promise<number> {
  const table = page.getByRole('table', { name: /Bucket data table/ });
  const row = table.getByRole('row').filter({ has: page.getByRole('rowheader', { name: 'NPA', exact: true }) });
  return Number(await row.getByRole('cell').nth(1).innerText());
}

// The journeys change global state (policy version, business date), so they run in order, in the
// dedicated project, after every screen spec. Each role gets its own context at its target viewport.
test.describe('E11-S4 full loan lifecycle journeys', () => {
  test.describe.configure({ mode: 'serial', timeout: 180_000 });

  test('F235 + F239: a published policy change applies to the next application', async ({ browser, baseURL, request }) => {
    const before = await withApiSession(request, 'policyManager', async (headers) => {
      const response = await request.get('/api/v1/policies/active', { headers });
      return (await response.json()) as PolicyHead;
    });
    const personal = await catalogueProduct(request, 'PERSONAL');

    const manager = await openAs(browser, baseURL, 'policyManager');
    await expect(manager.page.getByRole('heading', { name: 'Policy editor' })).toBeVisible();
    const scope = await expandPanel(manager.page, 'PERSONAL');
    const income = scope.getByLabel('Minimum monthly income', { exact: true });
    await income.fill('30000.00');
    await income.blur();
    await scanScreen(manager.page);
    await manager.page.getByRole('button', { name: 'Publish', exact: true }).click();
    const dialog = manager.page.getByRole('dialog');
    await dialog.getByLabel('Change note (required)').fill('E2E journey 1: raise the PERSONAL income floor');
    await dialog.getByRole('button', { name: 'Publish', exact: true }).click();
    const published = before.version + 1;
    await expect(manager.page.getByText(`Published version ${published}`)).toBeVisible();
    await manager.context.close();

    const applicant = await openAs(browser, baseURL, 'applicant');
    const page = applicant.page;
    await scanScreen(page);
    await chooseProduct(page, personal);
    await fillApplication(page, personal, '28000');
    await page.getByRole('button', { name: 'Submit application' }).click();
    const alert = page.getByRole('alert');
    await expect(alert).toContainText(INCOME_MESSAGE);
    await expect(alert).not.toContainText('R-INC-01');
    await scanScreen(page);

    await page.getByLabel('Monthly income (take-home)').fill('80000');
    await page.getByRole('button', { name: 'Submit application' }).click();
    await receiptId(page);
    await expect(page.locator('dt', { hasText: 'Policy version' }).locator('xpath=following-sibling::dd[1]')).toHaveText(`v${published}`);
    await expect(page.getByRole('region', { name: 'Decision' })).toBeVisible();
    await scanScreen(page);
    await applicant.context.close();
  });

  test('F236 + F239: apply, verify, approve, disburse, repay across all roles', async ({ browser, baseURL, request }) => {
    const personal = await catalogueProduct(request, 'PERSONAL');

    const applicant = await openAs(browser, baseURL, 'applicant');
    await chooseProduct(applicant.page, personal);
    await fillApplication(applicant.page, personal, '500000');
    await applicant.page.getByRole('button', { name: 'Submit application' }).click();
    const applicationId = await receiptId(applicant.page);
    const uploads = applicant.page.getByRole('button', { name: /^Upload / });
    while ((await uploads.count()) > 0) {
      const row = applicant.page.locator('li.doc').filter({ has: uploads }).first();
      const pending = await uploads.count();
      await row.locator('input[type="file"]').setInputFiles(PDF);
      await expect(uploads).toHaveCount(pending - 1);
    }
    await expect(applicant.page.getByRole('status').filter({ hasText: /Your application is now with our verification team/ })).toBeVisible();
    await scanScreen(applicant.page);

    const underwriter = await openAs(browser, baseURL, 'underwriter');
    await scanScreen(underwriter.page);
    await underwriter.page.goto(`/workbench/${applicationId}`);
    await expect(underwriter.page.getByRole('heading', { level: 1, name: `Application ${applicationId}` })).toBeVisible();
    const enabled = underwriter.page.getByRole('button', { name: /^Verify / }).and(underwriter.page.locator(':enabled'));
    for (let open = await enabled.count(); open > 0; open -= 1) {
      await enabled.first().click();
      await expect(enabled).toHaveCount(open - 1);
    }
    await scanScreen(underwriter.page);
    await underwriter.page.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect(underwriter.page.locator('tl-status-chip').filter({ hasText: 'Approved' })).toBeVisible();
    await underwriter.context.close();

    const loanId = await pendingLoanId(request, applicationId);
    const operations = await openAs(browser, baseURL, 'operations');
    await navigate(operations.page, 'Disbursements');
    const row = operations.page.getByRole('row').filter({ hasText: loanId });
    await row.getByRole('button', { name: `Disburse loan ${loanId}` }).click();
    const dialog = operations.page.getByRole('dialog', { name: new RegExp(`Disburse loan ${loanId}`) });
    await dialog.getByLabel('Funding source').selectOption('NEFT-STUB');
    await scanScreen(operations.page);
    await dialog.getByRole('button', { name: 'Confirm disbursement' }).click();
    await expect(operations.page.getByText(new RegExp(`Disbursed ${loanId}\\. Reference NEFT-STUB-\\d+`))).toBeVisible();
    await operations.context.close();

    const page = applicant.page;
    await navigate(page, 'Repay');
    await page.locator('.loan-button').filter({ hasText: loanId }).click();
    const summary = page.locator('tl-loan-summary-card');
    await expect(summary.getByRole('heading', { level: 2 })).toContainText(loanId);
    await expect(page.locator('tl-schedule-table tbody tr').first()).toBeVisible();
    await scanScreen(page);
    const emi = (await summary.locator('[data-field="emi"]').innerText()).replace(/[₹,]/g, '');
    await page.getByLabel(/Amount to pay/).fill(emi);
    await page.getByRole('button', { name: 'Pay now' }).click();
    await expect(page.getByRole('status').filter({ hasText: 'Payment received' })).toBeVisible();
    await expect(summary.locator('[data-field="bucket"] .chip-text')).toHaveText('Current');
    await scanScreen(page);
    await applicant.context.close();

    const loan = await withApiSession(request, 'applicant', async (headers) => {
      const response = await request.get(`/api/v1/loans/${loanId}`, { headers });
      return (await response.json()) as { state: string; bucket: string };
    });
    expect(loan).toMatchObject({ state: 'ACTIVE', bucket: 'CURRENT' });
  });

  test('F237 + F239: an admin override is audited and routes to the underwriter queue', async ({ browser, baseURL, request }) => {
    const admin = await openAs(browser, baseURL, 'admin');
    const page = admin.page;
    await expect(page.getByRole('heading', { name: 'Administration' })).toBeVisible();
    await page.getByLabel('Status', { exact: true }).selectOption('AUTO_REJECTED');
    await expect(page).toHaveURL(/[?&]status=AUTO_REJECTED/);
    const rows = page.locator('tbody').getByRole('row');
    await expect(rows.first()).toContainText('Auto rejected');
    const overrides = page.getByRole('button', { name: /^Override APP-/ });
    const label = (await overrides.first().getAttribute('aria-label')) ?? '';
    const applicationId = label.replace('Override ', '');
    expect(applicationId).toMatch(/^APP-\d+$/);
    await scanScreen(page);

    await overrides.first().click();
    const dialog = page.getByRole('dialog', { name: 'Override auto-reject' });
    const reason = dialog.getByLabel('Reason code');
    await reason.selectOption({ index: 1 });
    const code = await reason.inputValue();
    await dialog.getByLabel(/Comment/).fill('E2E journey 3: income verified manually');
    await scanScreen(page);
    await dialog.getByRole('button', { name: 'Confirm override' }).click();
    await expect(page.getByText(`Override recorded for ${applicationId}`)).toBeVisible();
    await expect(page.getByRole('row').filter({ hasText: applicationId })).toContainText('Overridden');

    await page.getByRole('navigation', { name: 'Admin views' }).getByRole('link', { name: 'Audit log' }).click();
    await page.getByLabel('Action', { exact: true }).selectOption('DECISION_OVERRIDDEN');
    const entry = page.locator('tbody').getByRole('row').filter({ hasText: applicationId });
    await expect(entry).toContainText('DECISION_OVERRIDDEN');
    await expect(entry).toContainText(`AUTO_REJECT overridden with reason ${code}`);
    await expect(entry).toContainText('Arjun Kapoor');
    await scanScreen(page);
    await admin.context.close();

    const underwriter = await openAs(browser, baseURL, 'underwriter');
    const queued = underwriter.page.getByRole('row').filter({ has: underwriter.page.getByRole('link', { name: applicationId, exact: true }) });
    await expect(queued).toContainText('Overridden');
    await scanScreen(underwriter.page);
    await underwriter.context.close();
  });

  test('F238 + F239: advancing the business date and running EOD moves an unpaid loan to NPA', async ({ browser, baseURL, request }) => {
    const personal = await catalogueProduct(request, 'PERSONAL');
    const loanId = await provisionActiveLoan(request, personal);

    const admin = await openAs(browser, baseURL, 'admin');
    await admin.page.getByRole('navigation', { name: 'Admin views' }).getByRole('link', { name: 'Portfolio' }).click();
    await expect(admin.page.getByRole('table', { name: /Bucket data table/ })).toBeVisible();
    const before = await npaCount(admin.page);
    await scanScreen(admin.page);

    const operations = await openAs(browser, baseURL, 'operations');
    const ops = operations.page;
    await expect(ops.getByRole('heading', { name: 'Operations', level: 1 })).toBeVisible();
    await ops.getByLabel('Advance by days').fill('125');
    await ops.getByRole('button', { name: 'Advance', exact: true }).click();
    await expect(ops.getByRole('region', { name: 'Business date' }).locator('.current')).not.toHaveText('');
    const eod = ops.getByRole('region', { name: 'End of day' });
    const run = ops.waitForResponse((r) => r.url().endsWith('/api/v1/operations/eod') && r.request().method() === 'POST');
    await eod.getByRole('button', { name: 'Run end-of-day' }).click();
    const summary = (await (await run).json()) as EodSummary;
    await expect(eod.getByRole('table', { name: 'Loans per bucket after end-of-day' })).toBeVisible();
    await scanScreen(ops);
    await operations.context.close();

    const moved = summary.changes.filter((change) => change.to_bucket === 'NPA');
    expect(moved.map((change) => change.loan_id), 'the unpaid loan moved to NPA').toContain(loanId);

    await admin.page.reload();
    await expect(admin.page.getByRole('table', { name: /Bucket data table/ })).toBeVisible();
    // Seeded delinquent loans may cross the 90-day line in the same run; the table must show every move.
    await expect.poll(() => npaCount(admin.page)).toBe(before + moved.length);
    expect(moved.length).toBeGreaterThanOrEqual(1);
    await scanScreen(admin.page);
    await admin.context.close();
  });
});
