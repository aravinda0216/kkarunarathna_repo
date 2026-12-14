import AxeBuilder from '@axe-core/playwright';
import { expect, type Page } from '@playwright/test';

const BLOCKING_IMPACTS = new Set(['serious', 'critical']);

/** Fails when axe-core reports any serious or critical violation on the current page. */
export async function expectNoSeriousA11yViolations(page: Page): Promise<void> {
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  const blocking = results.violations.filter(
    (violation) => violation.impact !== undefined && violation.impact !== null && BLOCKING_IMPACTS.has(violation.impact),
  );
  const summary = blocking.map((v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s)`);
  expect(summary, `serious/critical axe violations:\n${summary.join('\n')}`).toEqual([]);
}

/**
 * Turns CSS animations and transitions off so axe scores settled colours: text caught mid
 * fade-in (e.g. a mat-error) or under a closing overlay otherwise fails color-contrast at random.
 */
export async function settleAnimations(page: Page): Promise<void> {
  await expect(page.getByRole('listbox')).toHaveCount(0);
  await page.addStyleTag({
    content: '*, *::before, *::after { animation: none !important; transition: none !important; }',
  });
}
