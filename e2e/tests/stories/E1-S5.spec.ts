import { expect, test } from '@playwright/test';
import { expectNoSeriousA11yViolations } from '../../fixtures/axe';

test.describe('E1-S5 app shell', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('mat-toolbar')).toBeVisible();
  });

  test('has no serious or critical axe violations', async ({ page }) => {
    await expectNoSeriousA11yViolations(page);
  });

  test('renders a TrueLend toolbar and exactly one main landmark', async ({ page }) => {
    await expect(page.locator('mat-toolbar')).toContainText('TrueLend');
    await expect(page.getByRole('banner')).toContainText('TrueLend');
    await expect(page.getByRole('main')).toHaveCount(1);
  });

  test('fits the viewport without horizontal overflow and shows the title unclipped', async ({
    page,
  }) => {
    const overflow = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }));
    expect(overflow.scrollWidth).toBeLessThanOrEqual(overflow.clientWidth);

    const title = page.locator('mat-toolbar').getByText('TrueLend');
    await expect(title).toBeVisible();
    const box = await title.boundingBox();
    const viewport = page.viewportSize();
    expect(box).not.toBeNull();
    expect(box?.x ?? -1).toBeGreaterThanOrEqual(0);
    expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(viewport?.width ?? 0);
  });

  test('exposes a visible keyboard focus indicator on the title link', async ({ page }) => {
    await page.keyboard.press('Tab'); // skip link
    await page.keyboard.press('Tab'); // toolbar title link
    const link = page.getByRole('link', { name: 'TrueLend' });
    await expect(link).toBeFocused();
    const outline = await link.evaluate((el) => getComputedStyle(el).outlineStyle);
    expect(outline).not.toBe('none');
  });

  test('renders without any backend running', async ({ page }) => {
    const apiCalls: string[] = [];
    page.on('request', (request) => {
      if (request.url().includes('/api/')) {
        apiCalls.push(request.url());
      }
    });
    await page.reload();
    await expect(page.locator('mat-toolbar')).toBeVisible();
    expect(apiCalls).toEqual([]);
  });

  for (const width of [360, 1280]) {
    test(`signed-in shell has no serious axe violations and a visible Sign out focus ring at ${width}px`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.evaluate(() => {
        sessionStorage.setItem(
          'truelend.session',
          JSON.stringify({
            token: 'e2e-token',
            user: {
              id: 'u-1',
              email: 'underwriter@example.com',
              display_name: 'Uma Underwriter',
              role: 'UNDERWRITER',
            },
          }),
        );
      });
      await page.reload();
      const signOut = page.getByRole('button', { name: 'Sign out' });
      await expect(signOut).toBeVisible();
      await expectNoSeriousA11yViolations(page);

      await signOut.focus();
      await page.keyboard.press('Shift+Tab');
      await page.keyboard.press('Tab');
      await expect(signOut).toBeFocused();
      const outline = await signOut.evaluate((el) => {
        const style = getComputedStyle(el);
        return { style: style.outlineStyle, width: parseFloat(style.outlineWidth) };
      });
      expect(outline.style).not.toBe('none');
      expect(outline.width).toBeGreaterThanOrEqual(2);
    });
  }
});
