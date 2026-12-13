import { expect, test, type Page } from '@playwright/test';
import { expectNoSeriousA11yViolations } from '../../fixtures/axe';
import {
  SEEDED_IDENTITIES,
  signInAs,
  type IdentityKey,
  type Role,
  type SeededIdentity,
} from '../../fixtures/auth.fixture';

const IDENTITY_KEYS = Object.keys(SEEDED_IDENTITIES) as IdentityKey[];

const NAV_LABELS: Record<Role, string[]> = {
  APPLICANT: ['Apply', 'Track', 'Repay'],
  POLICY_MANAGER: ['Policy Editor'],
  UNDERWRITER: ['Workbench'],
  OPERATIONS: ['Repayments & EOD', 'Disbursements'],
  ADMIN: ['Admin Dashboard'],
};

/** One route owned by each role, used to probe the guards. */
const ROLE_ROUTES: Record<Role, string> = {
  APPLICANT: '/apply',
  POLICY_MANAGER: '/policy',
  UNDERWRITER: '/workbench',
  OPERATIONS: '/operations',
  ADMIN: '/admin',
};

const GUARDED_PATHS = [
  '/apply',
  '/track',
  '/repay',
  '/policy',
  '/workbench',
  '/operations',
  '/operations/disbursements',
  '/admin',
  '/admin/portfolio',
  '/admin/audit-log',
];

async function mainNavLabels(page: Page): Promise<string[]> {
  return page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link').allInnerTexts();
}

test.describe('E2-S5 sign in as... and role-based navigation', () => {
  test('F050: lists every seeded user with display name and role label', async ({ page, request }) => {
    const response = await request.get('/api/v1/auth/users');
    expect(response.ok()).toBe(true);
    const seeded = (await response.json()) as { items: { display_name: string }[]; total: number };

    await page.goto('/sign-in');
    await expect(page.getByRole('heading', { name: 'Sign in as...' })).toBeVisible();
    await expect(page.getByRole('radio')).toHaveCount(seeded.total);
    for (const identity of Object.values(SEEDED_IDENTITIES)) {
      const option = page.getByRole('radio', { name: new RegExp(identity.displayName) });
      await expect(option).toBeVisible();
      await expect(option).toHaveAccessibleName(new RegExp(identity.roleLabel));
    }
  });

  test('sign-in screen has no serious axe violations and no horizontal overflow', async ({ page }) => {
    await page.goto('/sign-in');
    await expect(page.getByRole('radio').first()).toBeVisible();
    await expectNoSeriousA11yViolations(page);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
  });

  test('requires a selection before signing in', async ({ page }) => {
    await page.goto('/sign-in');
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByRole('alert')).toContainText('Select a user to continue');
    await expect(page).toHaveURL('/sign-in');
  });

  for (const key of IDENTITY_KEYS) {
    const identity: SeededIdentity = SEEDED_IDENTITIES[key];

    test(`F051/F053: ${identity.displayName} lands on ${identity.home} with a role toolbar`, async ({ page }) => {
      await signInAs(page, key);

      const banner = page.getByRole('banner');
      await expect(banner).toContainText(identity.displayName);
      await expect(banner).toContainText(identity.roleLabel);
      await expect(banner).toContainText(/Business date:\s*\d{1,2} [A-Z][a-z]{2} \d{4}/);
      expect(await mainNavLabels(page)).toEqual(NAV_LABELS[identity.role]);
      await expectNoSeriousA11yViolations(page);
    });
  }

  for (const key of IDENTITY_KEYS) {
    const identity: SeededIdentity = SEEDED_IDENTITIES[key];
    const foreignRoutes = Object.entries(ROLE_ROUTES).filter(([role]) => role !== identity.role);

    test(`F052: ${identity.displayName} is redirected home from other roles' routes`, async ({ page }) => {
      await signInAs(page, key);
      for (const [, route] of foreignRoutes) {
        await page.goto(route);
        await expect(page).toHaveURL(identity.home);
      }
    });
  }

  test('F052: an applicant opening /admin lands on /apply', async ({ page }) => {
    await signInAs(page, 'applicant');
    await page.goto('/admin');
    await expect(page).toHaveURL('/apply');
    await expect(page.getByRole('navigation', { name: 'Main navigation' })).not.toContainText('Admin');
  });

  test('anonymous visitors are sent to /sign-in from every guarded route', async ({ page }) => {
    for (const path of GUARDED_PATHS) {
      await page.goto(path);
      await expect(page).toHaveURL('/sign-in');
    }
  });

  test('F053: Sign out clears the token and returns to /sign-in', async ({ page }) => {
    await signInAs(page, 'underwriter');
    await page.getByRole('button', { name: 'Sign out' }).click();

    await expect(page).toHaveURL('/sign-in');
    await expect(page.getByRole('button', { name: 'Sign out' })).toHaveCount(0);
    expect(await page.evaluate(() => sessionStorage.getItem('truelend.session'))).toBeNull();
    await page.goto('/workbench');
    await expect(page).toHaveURL('/sign-in');
  });

  test('the admin landing offers the three admin views', async ({ page }) => {
    await signInAs(page, 'admin');
    const tabs = page.getByRole('navigation', { name: 'Admin views' });
    await expect(tabs.getByRole('link')).toHaveText(['Applications', 'Portfolio', 'Audit log']);
    await tabs.getByRole('link', { name: 'Portfolio' }).click();
    await expect(page).toHaveURL('/admin/portfolio');
  });
});
