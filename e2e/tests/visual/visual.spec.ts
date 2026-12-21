import { expect, test, type Locator, type Page } from '@playwright/test';
import { signInAs } from '../../fixtures/auth.fixture';
import { settleAnimations } from '../../fixtures/axe';

/**
 * Visual regression baselines for four key screens at 360 px (project visual-360px) and
 * 1280 px (visual-1280px). Run on a freshly started backend with SEED_DEMO_DATA=true and
 * nothing else writing to it (`npm run test:visual`); the data is the synthetic demo seed.
 * Dates and generated IDs move with the business clock and the run, so they are masked.
 * Baselines are Linux PNGs generated in CI (the e2e-visual job), never on a laptop.
 */

const SHOT = { fullPage: true, animations: 'disabled', caret: 'hide' } as const;

/** Text that changes from run to run: dates, timestamps and generated identifiers. */
function dynamic(page: Page): Locator[] {
  return [
    page.getByText(/\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}\b/),
    page.getByText(/\b\d{4}-\d{2}-\d{2}\b/),
    page.getByText(/\b(APP|LN|LOAN|INS|DEC)-[\w-]+\b/i),
  ];
}

async function ready(page: Page, heading: string | RegExp): Promise<void> {
  await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible();
  await settle(page);
}

/** Network quiet, animations off and the pointer parked in a corner (no hover styles). */
async function settle(page: Page): Promise<void> {
  await page.waitForLoadState('networkidle');
  await settleAnimations(page);
  await page.mouse.move(0, 0);
}

test.describe('visual baselines', () => {
  test('catalogue', async ({ page }) => {
    await signInAs(page, 'applicant');
    await ready(page, 'Choose a loan');
    await expect(page).toHaveScreenshot('catalogue.png', { ...SHOT, mask: dynamic(page) });
  });

  test('apply form', async ({ page }) => {
    await signInAs(page, 'applicant');
    await ready(page, 'Choose a loan');
    await page.getByRole('button', { name: /^Apply for / }).first().click();
    await ready(page, /^Apply: /);
    await expect(page).toHaveScreenshot('apply-form.png', { ...SHOT, mask: dynamic(page) });
  });

  test('underwriter workbench', async ({ page }) => {
    await signInAs(page, 'underwriter');
    await ready(page, 'Underwriter workbench');
    await expect(page).toHaveScreenshot('underwriter-workbench.png', { ...SHOT, mask: dynamic(page) });
  });

  test('repayment screen', async ({ page }) => {
    await signInAs(page, 'applicant');
    await page.goto('/repay');
    await settle(page);
    await expect(page).toHaveScreenshot('repayment.png', { ...SHOT, mask: dynamic(page) });
  });
});
