import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { SEEDED_IDENTITIES, signInAs, withApiSession, type IdentityKey } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

interface ActiveProduct {
  code: string;
  name: string;
  annual_rate: string;
}
interface PolicyDetail {
  version: number;
  status: string;
  published_by_name: string | null;
  change_note: string;
  document: { products: (ActiveProduct & Record<string, string | number | unknown[]>)[] };
}
interface VersionSummary {
  version: number;
  status: 'ACTIVE' | 'SUPERSEDED';
  change_note: string;
}
interface VersionPage {
  items: VersionSummary[];
  total: number;
}

/** Calls the API as `key` (through the SPA's /api proxy) and returns the parsed body. */
async function apiGet<T>(request: APIRequestContext, key: IdentityKey, path: string): Promise<T> {
  return withApiSession(request, key, async (headers) => {
    const response = await request.get(path, { headers });
    expect(response.ok(), `GET ${path}`).toBe(true);
    return (await response.json()) as T;
  });
}

const activePolicy = (request: APIRequestContext): Promise<PolicyDetail> =>
  apiGet<PolicyDetail>(request, 'policyManager', '/api/v1/policies/active');

/** A rate different from `rate`, always valid (> 0 and < 100). */
function otherRate(rate: string): string {
  const value = Number(rate);
  return (value < 50 ? value + 0.25 : value - 0.25).toFixed(2);
}

/** The oldest superseded version; publishes the active document again when none exists yet. */
async function supersededVersion(request: APIRequestContext): Promise<PolicyDetail> {
  const find = async (): Promise<VersionSummary | undefined> =>
    (await apiGet<VersionPage>(request, 'policyManager', '/api/v1/policies?limit=100')).items
      .filter((item) => item.status === 'SUPERSEDED')
      .sort((a, b) => a.version - b.version)[0];
  let found = await find();
  if (found === undefined) {
    const active = await activePolicy(request);
    await withApiSession(request, 'policyManager', async (headers) => {
      const response = await request.post('/api/v1/policies', {
        headers,
        data: { document: active.document, change_note: 'E2E: supersede the active version' },
      });
      expect(response.status()).toBe(201);
    });
    found = await find();
  }
  expect(found, 'a superseded version exists').toBeDefined();
  return apiGet<PolicyDetail>(request, 'policyManager', `/api/v1/policies/${found?.version}`);
}

function panel(page: Page, code: string): Locator {
  return page.locator('mat-expansion-panel').filter({
    has: page.locator('.code').getByText(code, { exact: true }),
  });
}

async function expand(page: Page, code: string): Promise<Locator> {
  const target = panel(page, code);
  const header = target.locator('mat-expansion-panel-header');
  if ((await header.getAttribute('aria-expanded')) !== 'true') {
    await header.click();
  }
  await expect(header).toHaveAttribute('aria-expanded', 'true');
  return target;
}

async function setField(scope: Locator, label: string, value: string): Promise<void> {
  const input = scope.getByLabel(label, { exact: true });
  await input.fill(value);
  await input.blur();
}

/** Opens the publish dialog, types the note and confirms. */
async function publishWithNote(page: Page, note: string): Promise<void> {
  await page.getByRole('button', { name: 'Publish', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Change note (required)').fill(note);
  await dialog.getByRole('button', { name: 'Publish', exact: true }).click();
}

test.describe('E4-S4 Publish with change note and read-only version history', () => {
  // Staff-only screen: the contract checks it at 1280 px, so the 360 px project skips it.
  test.skip(
    ({ viewport }) => (viewport?.width ?? 0) < 1280,
    'Staff screen: checked at 1280 px (P-G01)',
  );
  // Every publish creates a version, so the tests read the live active version themselves.
  test.describe.configure({ mode: 'serial' });

  let policy: PolicyDetail;
  let first: ActiveProduct;

  test.beforeEach(async ({ page, request }) => {
    policy = await activePolicy(request);
    first = policy.document.products[0] as ActiveProduct;
    await signInAs(page, 'policyManager');
    await expect(page.getByRole('heading', { name: 'Policy editor' })).toBeVisible();
    await expect(page.locator('mat-expansion-panel')).toHaveCount(policy.document.products.length);
  });

  test('F088: Publish asks for a change note, then posts and confirms the new version', async ({
    page,
    request,
  }) => {
    const scope = await expand(page, first.code);
    await setField(scope, 'Annual interest rate', otherRate(first.annual_rate));
    await page.getByRole('button', { name: 'Publish', exact: true }).click();

    const dialog = page.getByRole('dialog');
    await expect(dialog).toContainText(`version ${policy.version + 1}`);
    const confirm = dialog.getByRole('button', { name: 'Publish', exact: true });
    await expect(confirm).toBeDisabled();
    const note = dialog.getByLabel('Change note (required)');
    await note.fill('   ');
    await note.blur();
    await expect(dialog.getByText('A change note is required')).toBeVisible();
    await expect(confirm).toBeDisabled();

    await note.fill('E2E: adjust the rate for the festive season');
    await expect(confirm).toBeEnabled();
    await confirm.click();

    await expect(page.getByText(`Published version ${policy.version + 1}`)).toBeVisible();
    await expect(dialog).toHaveCount(0);
    await expect(page.locator('.version dd')).toHaveText(`v${policy.version + 1}`);
    const after = await activePolicy(request);
    expect(after.version).toBe(policy.version + 1);
    expect(after.change_note).toBe('E2E: adjust the rate for the festive season');
  });

  test('F089: a server 422 is shown next to the matching product field', async ({ page, request }) => {
    const message = 'Product name must be 1 to 60 characters';
    await page.route('**/api/v1/policies', async (route) => {
      if (route.request().method() !== 'POST') {
        await route.fallback();
        return;
      }
      await route.fulfill({
        status: 422,
        contentType: 'application/json',
        body: JSON.stringify({
          code: 'VALIDATION_ERROR',
          message: 'The policy is invalid',
          details: { errors: [{ product_code: first.code, field: 'name', message }] },
        }),
      });
    });
    const scope = await expand(page, first.code);
    await publishWithNote(page, 'E2E: rename a product');

    await expect(page.getByRole('alert')).toContainText('Publish failed: the server found 1 validation error');
    await expect(scope.locator('mat-form-field').filter({ hasText: 'Product name' }).getByText(message)).toBeVisible();
    await expect(page.getByRole('button', { name: 'Publish', exact: true })).toBeDisabled();
    expect((await activePolicy(request)).version).toBe(policy.version);

    await setField(scope, 'Product name', `${first.name} `);
    await expect(page.getByText(message)).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Publish', exact: true })).toBeEnabled();
  });

  test('F090: the History tab lists versions newest first with every column', async ({ page, request }) => {
    const versions = await apiGet<VersionPage>(request, 'policyManager', '/api/v1/policies?limit=100');
    await page.getByRole('link', { name: 'History', exact: true }).click();
    await expect(page).toHaveURL(/\/policy\/history$/);
    await expect(page.getByRole('heading', { name: 'Version history' })).toBeVisible();

    const table = page.getByRole('table', { name: 'Policy versions, newest first' });
    await expect(table.getByRole('columnheader')).toHaveText([
      'Version',
      'Status',
      'Published by',
      'Published at',
      'Change note',
      'Actions',
    ]);
    const rows = table.locator('tbody tr');
    await expect(rows).toHaveCount(versions.items.length);
    const newest = [...versions.items].sort((a, b) => b.version - a.version);
    for (const [index, expected] of newest.entries()) {
      const row = rows.nth(index);
      await expect(row.locator('.badge')).toHaveText(`v${expected.version}`);
      await expect(row).toContainText(expected.status === 'ACTIVE' ? 'Active' : 'Superseded');
      await expect(row).toContainText(expected.change_note);
      await expect(row.locator('time')).toContainText('UTC');
    }
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
  });

  test('F091: a superseded version opens read-only with no Publish button', async ({ page, request }) => {
    const oldest = await supersededVersion(request);
    const n = oldest.version;
    await page.getByRole('link', { name: 'History', exact: true }).click();
    await page.getByRole('link', { name: `View v${n}`, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`/policy/versions/${n}$`));

    await expect(page.getByRole('heading', { name: `Version ${n} (Superseded): read-only` })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Publish' })).toHaveCount(0);
    const product = oldest.document.products[0] as ActiveProduct;
    const scope = await expand(page, product.code);
    const rate = scope.getByLabel('Annual interest rate', { exact: true });
    await expect(rate).toHaveValue(product.annual_rate);
    await expect(rate).toHaveJSProperty('readOnly', true);
    await expect(scope.getByPlaceholder('Add a document type')).toHaveCount(0);
    await expect(scope.getByRole('button', { name: /^Remove / })).toHaveCount(0);

    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
    await page.getByRole('link', { name: 'Back to history' }).click();
    await expect(page).toHaveURL(/\/policy\/history$/);
  });

  test('F092: a threshold published in the editor applies to the next application (SM-01)', async ({
    page,
    request,
  }) => {
    const rate = otherRate(first.annual_rate);
    const scope = await expand(page, first.code);
    await setField(scope, 'Annual interest rate', rate);
    await publishWithNote(page, 'E2E SM-01: new rate applies without a restart');
    await expect(page.getByText(`Published version ${policy.version + 1}`)).toBeVisible();

    // The catalogue is built from the ACTIVE policy on every request: no restart needed.
    const catalogue = await apiGet<{
      policy_version: number;
      products: { product_code: string; annual_rate: string }[];
    }>(request, 'applicant', '/api/v1/catalogue');
    expect(catalogue.policy_version).toBe(policy.version + 1);
    expect(catalogue.products.find((p) => p.product_code === first.code)?.annual_rate).toBe(rate);

    // The next new application is pinned to the version that was just published.
    const application = await withApiSession(request, 'secondApplicant', async (headers) => {
      const response = await request.post('/api/v1/applications', {
        headers,
        data: {
          product_code: first.code,
          amount: '500000.00',
          tenure_months: 36,
          declared_monthly_income: '120000.00',
          date_of_birth: '1986-03-01',
          pan: 'TRLPA0002K',
          aadhaar: '800000000101',
        },
      });
      expect(response.status(), SEEDED_IDENTITIES.secondApplicant.displayName).toBe(201);
      return (await response.json()) as { policy_version: number };
    });
    expect(application.policy_version).toBe(policy.version + 1);
  });
});
