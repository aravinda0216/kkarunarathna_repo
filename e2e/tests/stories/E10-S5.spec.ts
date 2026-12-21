import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

interface Portfolio {
  active_loan_count: number;
  total_outstanding_principal: string;
  total_overdue: string;
  by_product: { product_name: string; loan_count: number; outstanding_principal: string }[];
  by_bucket: { bucket: string; loan_count: number; outstanding_principal: string }[];
}

interface AuditPage {
  items: { action: string }[];
  total: number;
}

const BUCKET_LABELS = ['Current', 'DPD-30', 'DPD-60', 'DPD-90', 'NPA'];
const BUCKET_KEYS = ['CURRENT', 'DPD_30', 'DPD_60', 'DPD_90', 'NPA'];
const AUDIT_HEADERS = ['Timestamp', 'Actor', 'Role', 'Action', 'Entity', 'Entity id', 'Policy', 'Summary'];
const RAW_PAN = /\b(?!XXXXX)[A-Za-z]{5}\d{4}[A-Za-z]\b/;
const RAW_AADHAAR = /(?<![\d])\d{4}[\s-]?\d{4}[\s-]?\d{4}(?![\d])/;

function inr(value: string): string {
  const [whole = '0', fraction = '00'] = value.split('.');
  const head = whole.length > 3 ? `${whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ',')},${whole.slice(-3)}` : whole;
  return `₹${head}.${fraction}`;
}

async function adminGet<T>(request: APIRequestContext, path: string): Promise<T> {
  return withApiSession(request, 'admin', async (headers) => {
    const response = await request.get(path, { headers });
    expect(response.ok(), path).toBe(true);
    return (await response.json()) as T;
  });
}

async function openTab(page: Page, name: 'Portfolio' | 'Audit log'): Promise<void> {
  await page.getByRole('navigation', { name: 'Admin views' }).getByRole('link', { name }).click();
}

test.describe('E10-S5 Admin portfolio dashboard and audit log', () => {
  test.skip(({ viewport }) => (viewport?.width ?? 0) < 1280, 'Staff screen: checked at 1280 px');

  test.beforeEach(async ({ page }) => {
    await signInAs(page, 'admin');
    await expect(page.getByRole('heading', { name: 'Administration' })).toBeVisible();
  });

  test('F215: portfolio shows loans and principal per product and bucket, plus total overdue', async ({ page, request }) => {
    const portfolio = await adminGet<Portfolio>(request, '/api/v1/admin/portfolio');
    await openTab(page, 'Portfolio');
    await expect(page.getByText(String(portfolio.active_loan_count), { exact: true }).first()).toBeVisible();
    await expect(page.getByText(inr(portfolio.total_overdue)).first()).toBeVisible();
    await expect(page.getByText(inr(portfolio.total_outstanding_principal)).first()).toBeVisible();

    const buckets = page.getByRole('table', { name: /Bucket data table/ });
    for (const [index, key] of BUCKET_KEYS.entries()) {
      const expected = portfolio.by_bucket.find((row) => row.bucket === key);
      const row = buckets.getByRole('row').filter({ has: page.getByRole('rowheader', { name: BUCKET_LABELS[index], exact: true }) });
      await expect(row).toContainText(String(expected?.loan_count ?? 0));
      await expect(row).toContainText(inr(expected?.outstanding_principal ?? '0.00'));
    }
    const products = page.getByRole('table', { name: /Product data table/ });
    for (const product of portfolio.by_product) {
      const row = products.getByRole('row').filter({ has: page.getByRole('rowheader', { name: product.product_name, exact: true }) });
      await expect(row).toContainText(String(product.loan_count));
      await expect(row).toContainText(inr(product.outstanding_principal));
    }
  });

  test('F216: each chart has a data table with text bucket labels', async ({ page }) => {
    await openTab(page, 'Portfolio');
    await expect(page.getByRole('table', { name: /same data as the chart/ })).toHaveCount(2);
    const rowHeaders = await page.getByRole('table', { name: /Bucket data table/ }).getByRole('rowheader').allInnerTexts();
    expect(rowHeaders.slice(0, 5)).toEqual(BUCKET_LABELS);
    // The decorative charts are hidden from assistive technology; the tables carry the information.
    expect(await page.locator('.bar-chart[aria-hidden="true"]').count()).toBe(2);
  });

  test('F217: the audit log lists entries, filters by action and pages at 50', async ({ page, request }) => {
    const first = await adminGet<AuditPage>(request, '/api/v1/admin/audit-log?limit=50&offset=0');
    expect(first.items.length).toBeGreaterThan(0);
    await openTab(page, 'Audit log');
    await expect(page.getByRole('columnheader')).toHaveText(AUDIT_HEADERS);
    await expect(page.locator('tbody').getByRole('row')).toHaveCount(Math.min(first.total, 50));
    const range = page.getByRole('navigation', { name: 'Audit log pages' }).getByRole('status');
    await expect(range).toHaveText(`1–${Math.min(first.total, 50)} of ${first.total}`);
    const next = page.getByRole('button', { name: 'Next page' });
    if (first.total > 50) {
      await next.click();
      await expect(range).toHaveText(new RegExp(`^51–`));
    } else {
      await expect(next).toBeDisabled();
    }

    const action = first.items[0]?.action ?? 'SIGNED_IN';
    const filtered = await adminGet<AuditPage>(request, `/api/v1/admin/audit-log?limit=50&offset=0&action=${action}`);
    await page.getByLabel('Action', { exact: true }).selectOption(action);
    await expect(page.locator('tbody').getByRole('row')).toHaveCount(Math.min(filtered.total, 50));
    const actionCells = await page.locator('tbody tr td:nth-child(4)').allInnerTexts();
    expect(actionCells.every((cell) => cell.trim() === action)).toBe(true);
  });

  test('F218: audit entries never show a raw PAN or Aadhaar', async ({ page, request }) => {
    test.setTimeout(120_000);
    const first = await adminGet<AuditPage>(request, '/api/v1/admin/audit-log?limit=50&offset=0');
    const pages = Math.min(Math.ceil(first.total / 50), 20);
    await openTab(page, 'Audit log');
    const range = page.getByRole('navigation', { name: 'Audit log pages' }).getByRole('status');
    for (let index = 0; index < pages; index += 1) {
      // Wait for this page to render before reading it (the range text follows the loaded offset).
      await expect(range).toHaveText(new RegExp(`^${index * 50 + 1}–`));
      const text = await page.locator('table').innerText();
      expect(text).not.toMatch(RAW_PAN);
      expect(text).not.toMatch(RAW_AADHAAR);
      if (index < pages - 1) {
        await page.getByRole('button', { name: 'Next page' }).click();
      }
    }
  });

  test('F219: both tabs are keyboard operable with no serious axe violations at 1280 px', async ({ page }) => {
    await openTab(page, 'Portfolio');
    await expect(page.getByRole('table', { name: /Bucket data table/ })).toBeVisible();
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);

    const auditTab = page.getByRole('navigation', { name: 'Admin views' }).getByRole('link', { name: 'Audit log' });
    await auditTab.focus();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/admin\/audit-log$/);
    const action = page.getByLabel('Action', { exact: true });
    await action.focus();
    await page.keyboard.press('S'); // type-ahead picks SIGNED_IN with the list closed
    await expect(action).toHaveValue('SIGNED_IN');
    await expect(page.getByRole('navigation', { name: 'Audit log pages' })).toBeVisible();
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
  });
});
