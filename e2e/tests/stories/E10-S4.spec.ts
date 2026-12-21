import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

interface AppRow {
  id: string;
  applicant_name: string;
  product_code: string;
  state: string;
  policy_version: number;
}

async function adminGet<T>(request: APIRequestContext, path: string): Promise<T> {
  return withApiSession(request, 'admin', async (headers) => {
    const response = await request.get(path, { headers });
    expect(response.ok(), path).toBe(true);
    return (await response.json()) as T;
  });
}

async function applications(request: APIRequestContext, query = ''): Promise<AppRow[]> {
  const page = await adminGet<{ items: AppRow[] }>(request, `/api/v1/admin/applications?limit=50${query}`);
  return page.items;
}

function appRow(page: Page, id: string): Locator {
  return page.getByRole('row').filter({ hasText: id });
}

function tableRows(page: Page): Locator {
  return page.locator('tbody').getByRole('row');
}

test.describe('E10-S4 Admin applications list and override dialog', () => {
  test.skip(({ viewport }) => (viewport?.width ?? 0) < 1280, 'Staff screen: checked at 1280 px');
  // F214 changes an application's state, so the tests share state and run in order.
  test.describe.configure({ mode: 'serial' });

  let all: AppRow[];
  let rejected: AppRow;

  test.beforeEach(async ({ page, request }) => {
    all = await applications(request);
    const found = all.find((row) => row.state === 'AUTO_REJECTED');
    expect(found, 'an AUTO_REJECTED application exists').toBeDefined();
    rejected = found as AppRow;
    await signInAs(page, 'admin');
    await expect(page.getByRole('heading', { name: 'Administration' })).toBeVisible();
    await expect(tableRows(page)).toHaveCount(all.length);
  });

  test('F211: status and product filters update the rows and the URL query parameters @AC-10', async ({ page, request }) => {
    await page.getByLabel('Status', { exact: true }).selectOption('AUTO_REJECTED');
    const byStatus = await applications(request, '&status=AUTO_REJECTED');
    await expect(page).toHaveURL(/[?&]status=AUTO_REJECTED/);
    await expect(tableRows(page)).toHaveCount(byStatus.length);
    for (const row of byStatus) {
      await expect(appRow(page, row.id)).toBeVisible();
    }

    await page.getByLabel('Product', { exact: true }).selectOption(rejected.product_code);
    const both = await applications(request, `&status=AUTO_REJECTED&product=${rejected.product_code}`);
    await expect(page).toHaveURL(new RegExp(`product=${rejected.product_code}`));
    await expect(tableRows(page)).toHaveCount(both.length);
    for (const row of both) {
      await expect(appRow(page, row.id)).toContainText('Auto rejected');
    }

    await page.getByRole('button', { name: 'Clear filters' }).click();
    await expect(page).not.toHaveURL(/status=/);
    await expect(tableRows(page)).toHaveCount(all.length);
  });

  test('F211: filters in the URL are applied on load', async ({ page, request }) => {
    const expected = await applications(request, '&status=AUTO_REJECTED');
    await page.goto('/admin?status=AUTO_REJECTED');
    await expect(page.getByLabel('Status', { exact: true })).toHaveValue('AUTO_REJECTED');
    await expect(tableRows(page)).toHaveCount(expected.length);
  });

  test('F212: Override appears only on AUTO_REJECTED rows', async ({ page }) => {
    for (const row of all) {
      const button = appRow(page, row.id).getByRole('button', { name: `Override ${row.id}` });
      await expect(button).toHaveCount(row.state === 'AUTO_REJECTED' ? 1 : 0);
    }
  });

  test('F213: Confirm needs a pinned-policy reason code and a comment of 10+ characters', async ({ page, request }) => {
    const policy = await adminGet<{ document: { reason_codes: { code: string }[] } }>(request, `/api/v1/policies/${rejected.policy_version}`);
    await appRow(page, rejected.id).getByRole('button', { name: `Override ${rejected.id}` }).click();
    const dialog = page.getByRole('dialog', { name: 'Override auto-reject' });
    await expect(dialog).toBeVisible();
    const reason = dialog.getByLabel('Reason code');
    await expect(reason.locator('option')).toHaveCount(policy.document.reason_codes.length + 1);
    for (const { code } of policy.document.reason_codes) {
      await expect(reason.locator(`option[value="${code}"]`)).toHaveCount(1);
    }

    const confirm = dialog.getByRole('button', { name: 'Confirm override' });
    const comment = dialog.getByLabel(/Comment/);
    await expect(confirm).toBeDisabled();
    await reason.selectOption(policy.document.reason_codes[0]?.code ?? '');
    await comment.fill('too short');
    await expect(confirm).toBeDisabled();
    await comment.fill('0123456789');
    await expect(confirm).toBeEnabled();
    await reason.selectOption('');
    await expect(confirm).toBeDisabled();

    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
  });

  test('F213: keyboard operable and no serious axe violations at 1280 px', async ({ page }) => {
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
    const trigger = appRow(page, rejected.id).getByRole('button', { name: `Override ${rejected.id}` });
    await trigger.focus();
    await page.keyboard.press('Enter');
    const dialog = page.getByRole('dialog', { name: 'Override auto-reject' });
    await expect(dialog.getByLabel('Reason code')).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(trigger).toBeFocused();
  });

  test('F214: confirming marks the row Overridden and shows a snackbar @AC-10', async ({ page, request }) => {
    const policy = await adminGet<{ document: { reason_codes: { code: string }[] } }>(request, `/api/v1/policies/${rejected.policy_version}`);
    await appRow(page, rejected.id).getByRole('button', { name: `Override ${rejected.id}` }).click();
    const dialog = page.getByRole('dialog', { name: 'Override auto-reject' });
    await dialog.getByLabel('Reason code').selectOption(policy.document.reason_codes[0]?.code ?? '');
    await dialog.getByLabel(/Comment/).fill('Salary credit history verified manually');
    await dialog.getByRole('button', { name: 'Confirm override' }).click();

    await expect(dialog).toBeHidden();
    await expect(appRow(page, rejected.id)).toContainText('Overridden');
    await expect(appRow(page, rejected.id).getByRole('button', { name: /Override/ })).toHaveCount(0);
    await expect(page.getByText(`Override recorded for ${rejected.id}`)).toBeVisible();
    const after = await applications(request);
    expect(after.find((row) => row.id === rejected.id)?.state).toBe('OVERRIDDEN');
  });
});
