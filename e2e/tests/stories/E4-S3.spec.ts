import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

const MSG = {
  required: 'Required',
  codeExists: 'Code already exists',
  productUnique: 'Product code must be unique',
};
const GOLD_FIELDS: readonly (readonly [string, string])[] = [
  ['Product name', 'Gold Loan'],
  ['Minimum monthly income', '10000.00'],
  ['Minimum age', '21'],
  ['Maximum age', '70'],
  ['Minimum amount', '25000.00'],
  ['Maximum amount', '1000000.00'],
  ['Minimum tenure', '6'],
  ['Maximum tenure', '36'],
  ['Annual interest rate', '9.00'],
  ['Auto-approve score', '680'],
  ['Auto-reject score', '540'],
];

interface ReasonCode {
  code: string;
  internal_description: string;
  customer_message: string;
}
interface ActivePolicy {
  version: number;
  document: { products: { code: string; name: string }[]; reason_codes: ReasonCode[] };
}
interface EditorMetadata {
  required_reason_codes: string[];
}

async function apiGet<T>(request: APIRequestContext, path: string): Promise<T> {
  return withApiSession(request, 'policyManager', async (headers) => {
    const response = await request.get(path, { headers });
    expect(response.ok(), `GET ${path}`).toBe(true);
    return (await response.json()) as T;
  });
}

const activePolicy = (request: APIRequestContext): Promise<ActivePolicy> => apiGet(request, '/api/v1/policies/active');

const publishButton = (page: Page): Locator => page.getByRole('button', { name: 'Publish', exact: true });

async function openReasonCodes(page: Page): Promise<Locator> {
  await page.getByRole('link', { name: 'Reason codes', exact: true }).click();
  await expect(page).toHaveURL(/\/policy\?tab=reason-codes$/);
  const table = page.getByRole('table');
  await expect(table.locator('caption')).toHaveText('Reason codes in the draft policy');
  return table;
}

function row(table: Locator, code: string): Locator {
  return table.locator('tbody tr').filter({ has: table.page().locator('.code').getByText(code, { exact: true }) });
}

async function fillAddForm(page: Page, code: string, internal: string, customer: string): Promise<void> {
  const form = page.getByRole('form', { name: 'Add reason code' });
  await form.getByLabel('Code', { exact: true }).fill(code);
  await form.getByLabel('Internal description', { exact: true }).fill(internal);
  await form.getByLabel('Customer message', { exact: true }).fill(customer);
  await form.getByRole('button', { name: 'Add code' }).click();
}

async function fillGold(page: Page, scope: Locator): Promise<void> {
  await scope.getByLabel('Product code', { exact: true }).fill('GOLD');
  for (const [label, value] of GOLD_FIELDS) {
    await scope.getByLabel(label, { exact: true }).fill(value);
  }
  await scope.getByPlaceholder('Add a document type').click();
  await page.getByRole('option').first().click();
}

test.describe('E4-S3 Reason codes and add product', () => {
  // Staff-only screen: the contract checks it at 1280 px, so the 360 px project skips it.
  test.skip(({ viewport }) => (viewport?.width ?? 0) < 1280, 'Staff screen: checked at 1280 px');
  // F087 publishes a version; keep this file's tests in order so they never race each other.
  test.describe.configure({ mode: 'serial' });

  let policy: ActivePolicy;

  test.beforeEach(async ({ page, request }) => {
    policy = await activePolicy(request);
    await signInAs(page, 'policyManager');
    await expect(page.getByRole('heading', { name: 'Policy editor' })).toBeVisible();
    await expect(page.locator('mat-expansion-panel')).toHaveCount(policy.document.products.length);
  });

  test('F084: the table lists every reason code; an emptied message shows Required', async ({ page }) => {
    const table = await openReasonCodes(page);
    await expect(table.locator('tbody tr')).toHaveCount(policy.document.reason_codes.length);
    for (const reason of policy.document.reason_codes) {
      const target = row(table, reason.code);
      await expect(target.getByLabel(`Internal description for ${reason.code}`)).toHaveValue(reason.internal_description);
      await expect(target.getByLabel(`Customer message for ${reason.code}`)).toHaveValue(reason.customer_message);
    }

    const message = row(table, 'R-SCR-01').getByLabel('Customer message for R-SCR-01');
    await message.fill('');
    await message.blur();
    await expect(row(table, 'R-SCR-01').getByText(MSG.required, { exact: true })).toBeVisible();
    await expect(publishButton(page)).toBeDisabled();

    await message.fill('We cannot offer this loan at this time.');
    await expect(row(table, 'R-SCR-01').getByText(MSG.required, { exact: true })).toHaveCount(0);
    await expect(publishButton(page)).toBeEnabled();

    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
  });

  test('F085: a code can be added, a duplicate is refused and engine codes cannot be deleted', async ({
    page,
    request,
  }) => {
    const table = await openReasonCodes(page);
    await fillAddForm(page, 'R-CUS-01', 'Custom internal description', 'Custom customer message');
    await expect(table.locator('tbody tr')).toHaveCount(policy.document.reason_codes.length + 1);
    await expect(row(table, 'R-CUS-01').getByLabel('Customer message for R-CUS-01')).toHaveValue('Custom customer message');
    await expect(row(table, 'R-CUS-01').getByRole('button', { name: 'Delete R-CUS-01' })).toBeEnabled();

    await fillAddForm(page, 'R-SCR-01', 'Duplicate internal', 'Duplicate message');
    await expect(page.getByRole('form', { name: 'Add reason code' }).getByText(MSG.codeExists)).toBeVisible();
    await expect(table.locator('tbody tr')).toHaveCount(policy.document.reason_codes.length + 1);

    const { required_reason_codes: required } = await apiGet<EditorMetadata>(request, '/api/v1/policies/editor-metadata');
    expect(required).toContain('R-AGE-01');
    for (const code of required) {
      await expect(row(table, code).getByRole('button', { name: new RegExp(`^Delete ${code}`) })).toBeDisabled();
    }

    await row(table, 'R-CUS-01').getByRole('button', { name: 'Delete R-CUS-01' }).click();
    await expect(row(table, 'R-CUS-01')).toHaveCount(0);

    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
  });

  test('F086: Add product opens an empty form and a duplicate product code is refused', async ({ page }) => {
    const existing = policy.document.products[0];
    expect(existing, 'the active policy has a product').toBeDefined();
    await page.getByRole('button', { name: 'Add product' }).click();
    const panels = page.locator('mat-expansion-panel');
    await expect(panels).toHaveCount(policy.document.products.length + 1);
    const added = panels.last();
    await expect(added.locator('mat-expansion-panel-header')).toHaveAttribute('aria-expanded', 'true');
    const code = added.getByLabel('Product code', { exact: true });
    await expect(code).toBeFocused();
    await expect(code).toHaveValue('');
    await expect(added.getByLabel('Product name', { exact: true })).toHaveValue('');
    await expect(publishButton(page)).toBeDisabled();

    await code.fill(existing?.code ?? '');
    await expect(added.getByText(MSG.productUnique)).toBeVisible();
    await code.fill('NEWCODE');
    await expect(added.getByText(MSG.productUnique)).toHaveCount(0);

    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
  });

  test('F087: publishing a valid GOLD product puts it on the applicant catalogue', async ({
    page,
    request,
    browser,
  }) => {
    const hasGold = policy.document.products.some((product) => product.code === 'GOLD');
    if (!hasGold) {
      await page.getByRole('button', { name: 'Add product' }).click();
      const added = page.locator('mat-expansion-panel').last();
      await fillGold(page, added);
      await expect(publishButton(page)).toBeEnabled();
      await publishButton(page).click();
      const dialog = page.getByRole('dialog');
      await dialog.getByLabel('Change note (required)').fill('E2E: add the GOLD loan product');
      await dialog.getByRole('button', { name: 'Publish', exact: true }).click();
      await expect(page.getByText(`Published version ${policy.version + 1}`)).toBeVisible();
      await expect(page.locator('mat-expansion-panel')).toHaveCount(policy.document.products.length + 1);
    }
    const after = await activePolicy(request);
    expect(after.document.products.map((product) => product.code)).toContain('GOLD');

    const applicant = await browser.newContext({ viewport: { width: 360, height: 800 } });
    try {
      const applicantPage = await applicant.newPage();
      await signInAs(applicantPage, 'applicant');
      await expect(applicantPage.getByRole('heading', { name: 'Gold Loan' })).toBeVisible();
      await expect(applicantPage.getByRole('button', { name: 'Apply for Gold Loan' })).toBeVisible();
    } finally {
      await applicant.close();
    }
  });
});
