import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { signInAs } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations } from '../../fixtures/axe';

const API = process.env['E2E_API_URL'] ?? 'http://127.0.0.1:8000';
const MSG = {
  age: 'Minimum age must be less than maximum age',
  cutoffs: 'Auto-reject score must be less than auto-approve score',
  scoreRange: 'Score must be between 300 and 900',
  rate: 'Rate must be greater than 0',
  documents: 'At least one required document is needed',
};
const THRESHOLD_FIELDS = [
  ['Minimum monthly income', 'min_monthly_income'],
  ['Minimum age', 'min_age'],
  ['Maximum age', 'max_age'],
  ['Minimum amount', 'min_amount'],
  ['Maximum amount', 'max_amount'],
  ['Minimum tenure', 'min_tenure_months'],
  ['Maximum tenure', 'max_tenure_months'],
  ['Annual interest rate', 'annual_rate'],
  ['Auto-approve score', 'auto_approve_score'],
  ['Auto-reject score', 'auto_reject_score'],
] as const;

interface ActiveProduct {
  code: string;
  name: string;
  required_documents: { document_type: string; label: string }[];
  [field: string]: unknown;
}
interface ActivePolicy {
  version: number;
  document: { products: ActiveProduct[] };
}

/** The ACTIVE policy as the backend serves it; expected values are derived from it (contract Rule 3). */
async function activePolicy(request: APIRequestContext): Promise<ActivePolicy> {
  const signIn = await request.post(`${API}/api/v1/auth/sign-in`, {
    data: { user_id: 'u-policy-manager' },
  });
  expect(signIn.ok()).toBe(true);
  const { token } = (await signIn.json()) as { token: string };
  const response = await request.get(`${API}/api/v1/policies/active`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(response.ok()).toBe(true);
  return (await response.json()) as ActivePolicy;
}

function panel(page: Page, code: string): Locator {
  return page.locator('mat-expansion-panel').filter({
    has: page.locator('.code', { hasText: new RegExp(`^${code}$`) }),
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

function publish(page: Page): Locator {
  return page.getByRole('button', { name: 'Publish' });
}

test.describe('E4-S2 Policy Editor product forms', () => {
  test.skip(
    ({ viewport }) => (viewport?.width ?? 0) < 1280,
    'Staff screen: checked at 1280 px (P-G01)',
  );

  let policy: ActivePolicy;
  let first: ActiveProduct;

  test.beforeEach(async ({ page, request }) => {
    policy = await activePolicy(request);
    first = policy.document.products[0];
    await signInAs(page, 'policyManager');
    await expect(page.getByRole('heading', { name: 'Policy editor' })).toBeVisible();
    await expect(page.locator('mat-expansion-panel')).toHaveCount(policy.document.products.length);
  });

  test('F079: shows the active version and a pre-filled panel per product', async ({ page }) => {
    await expect(page.getByText(`v${policy.version}`, { exact: true })).toBeVisible();
    for (const product of policy.document.products) {
      const scope = await expand(page, product.code);
      for (const [label, key] of THRESHOLD_FIELDS) {
        await expect(scope.getByLabel(label, { exact: true })).toHaveValue(String(product[key]));
      }
      const chips = scope.locator('mat-chip-row .doc-label');
      await expect(chips).toHaveText(product.required_documents.map((d) => d.label));
    }
  });

  test('F080: a reversed age range shows an inline error and disables Publish', async ({
    page,
  }) => {
    const scope = await expand(page, first.code);
    await expect(publish(page)).toBeEnabled();
    await setField(scope, 'Minimum age', '60');
    await setField(scope, 'Maximum age', '21');
    await expect(scope.getByText(MSG.age).first()).toBeVisible();
    await expect(publish(page)).toBeDisabled();
  });

  test('F081: invalid cut-offs, out-of-range score and zero rate show field errors', async ({
    page,
  }) => {
    const scope = await expand(page, first.code);
    await setField(scope, 'Auto-approve score', '750');
    await setField(scope, 'Auto-reject score', '760');
    await expect(scope.getByText(MSG.cutoffs).first()).toBeVisible();
    await expect(publish(page)).toBeDisabled();

    await setField(scope, 'Auto-reject score', String(first['auto_reject_score']));
    await setField(scope, 'Auto-approve score', '950');
    await expect(scope.getByText(MSG.scoreRange).first()).toBeVisible();

    await setField(scope, 'Annual interest rate', '0');
    await expect(scope.getByText(MSG.rate).first()).toBeVisible();
    await expect(publish(page)).toBeDisabled();

    await setField(scope, 'Auto-approve score', String(first['auto_approve_score']));
    await setField(scope, 'Annual interest rate', String(first['annual_rate']));
    await expect(publish(page)).toBeEnabled();
  });

  test('F082: chips can be added and removed; removing every chip is an error', async ({
    page,
  }) => {
    const scope = await expand(page, first.code);
    const chips = scope.locator('mat-chip-row');
    const before = first.required_documents.length;

    const input = scope.getByPlaceholder('Add a document type');
    await input.click();
    const option = page.getByRole('option').first();
    const added = (await option.innerText()).trim();
    await option.click();
    await expect(chips).toHaveCount(before + 1);
    await expect(scope.locator('mat-chip-row .doc-label').last()).toHaveText(added);

    const labels = await scope.locator('mat-chip-row .doc-label').allInnerTexts();
    for (const [index, label] of labels.entries()) {
      await scope.getByRole('button', { name: `Remove ${label.trim()}`, exact: true }).click();
      await expect(chips).toHaveCount(labels.length - index - 1);
    }
    await expect(scope.getByText(MSG.documents)).toBeVisible();
    await expect(publish(page)).toBeDisabled();
  });

  test('F083: keyboard only, every control is named, no serious axe violations', async ({
    page,
  }) => {
    const second = policy.document.products[1] ?? first;
    const header = panel(page, second.code).locator('mat-expansion-panel-header');
    await header.focus();
    if ((await header.getAttribute('aria-expanded')) !== 'true') {
      await page.keyboard.press('Enter');
    }
    await expect(header).toHaveAttribute('aria-expanded', 'true');
    const scope = panel(page, second.code);

    await page.keyboard.press('Tab');
    await expect(scope.getByLabel('Product name', { exact: true })).toBeFocused();
    for (const [label] of THRESHOLD_FIELDS.slice(0, 3)) {
      await page.keyboard.press('Tab');
      await expect(scope.getByLabel(label, { exact: true })).toBeFocused();
    }
    await page.keyboard.press('Shift+Tab');
    await expect(scope.getByLabel('Minimum age', { exact: true })).toBeFocused();
    await page.keyboard.press('ControlOrMeta+a');
    const atMax = String(second['max_age']); // min age == max age is always an AC2 error
    await page.keyboard.type(atMax);
    await expect(scope.getByLabel('Minimum age', { exact: true })).toHaveValue(atMax);
    await expect(scope.getByText(MSG.age).first()).toBeVisible();

    const chips = scope.locator('mat-chip-row');
    const count = await chips.count();
    await chips.first().focus();
    await page.keyboard.press('Delete');
    await expect(chips).toHaveCount(count - 1);
    await scope.getByPlaceholder('Add a document type').focus();
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter');
    await expect(chips).toHaveCount(count);

    for (const control of await scope.locator('input').all()) {
      await expect(control).toHaveAccessibleName(/\S/);
    }
    // axe must score settled colours, not a mat-error or overlay caught mid-fade.
    await expect(page.getByRole('listbox')).toHaveCount(0);
    await page.addStyleTag({
      content:
        '*, *::before, *::after { animation: none !important; transition: none !important; }',
    });
    await expectNoSeriousA11yViolations(page);
  });
});
