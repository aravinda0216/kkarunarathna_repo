import { expect, test, type Locator, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';
import {
  MASKED_PAN,
  manualReviewApplication,
  queueFromApi,
  underwriterView,
  verifyAll,
  type Detail,
  type DocumentRow,
  type QueueItem,
  type ReasonCode,
} from '../../fixtures/workbench.fixture';

async function openReview(page: Page, application: Detail): Promise<void> {
  await signInAs(page, 'underwriter');
  await page.goto(`/workbench/${application.id}`);
  await expect(page.getByRole('heading', { level: 1, name: `Application ${application.id}` })).toBeVisible();
}

const docRow = (page: Page, label: string): Locator => page.getByRole('row').filter({ hasText: label });
const decisionButton = (page: Page, name: string): Locator => page.getByRole('button', { name, exact: true });

test.describe('E7-S5 Underwriter workbench', () => {
  // Staff-only screen: the contract checks it at 1280 px, so the 360 px project skips it.
  test.skip(({ viewport }) => (viewport?.width ?? 0) < 1280, 'Staff screen: checked at 1280 px');

  test('F162: the queue lists summary columns, oldest submission first', async ({ page, request }) => {
    await manualReviewApplication(request);
    const items = await queueFromApi(request);
    expect(items.length).toBeGreaterThan(1);
    const submitted = items.map((item) => item.submitted_at);
    expect(submitted, 'API order is oldest first').toEqual([...submitted].sort());

    await signInAs(page, 'underwriter');
    await expect(page.getByRole('heading', { level: 1, name: 'Underwriter workbench' })).toBeVisible();
    const headers = page.getByRole('columnheader');
    await expect(headers).toHaveText(['Application', 'Applicant', 'Product', 'Amount', 'State', 'Score', 'Documents verified']);

    const rows = page.getByRole('row').filter({ has: page.getByRole('link') });
    await expect(rows.first()).toBeVisible();
    const shownIds = await rows.locator('a').allTextContents();
    expect(shownIds.length).toBeGreaterThan(1);
    const current = await queueFromApi(request); // re-read: parallel tests may have added rows meanwhile
    const rank = new Map(current.map((item, index) => [item.id, index]));
    const ranks = shownIds.map((id) => rank.get(id));
    expect(ranks.every((value) => value !== undefined), 'every shown row is in the API queue').toBe(true);
    expect(ranks, 'rows keep the API order (oldest first)').toEqual([...ranks].sort((a, b) => (a ?? 0) - (b ?? 0)));

    const first = current.find((item) => item.id === shownIds[0]) as QueueItem;
    const firstRow = rows.first();
    await expect(firstRow).toContainText(first.applicant_name);
    await expect(firstRow).toContainText(first.product_name);
    await expect(firstRow).toContainText(`${first.document_counts.verified} / ${first.document_counts.total}`);
    await expect(firstRow).toContainText(first.score === null ? '-' : String(first.score));
  });

  test('F163: the detail shows score, Yes/No bureau flags, reason codes, policy version and masked PAN @AC-04', async ({ page, request }) => {
    const application = await underwriterView(request, await manualReviewApplication(request));
    await signInAs(page, 'underwriter');
    await page.goto(`/workbench/${application.id}`);
    await expect(page.getByRole('heading', { level: 1, name: `Application ${application.id}` })).toBeVisible();

    const main = page.getByRole('main');
    await expect(main).toContainText(`Policy v${application.policy_version}`);
    if (application.score !== null) {
      await expect(main).toContainText(String(application.score));
    }
    const yesNo = (value: boolean): string => (value ? 'Yes' : 'No');
    const flags = application.bureau_flags;
    expect(flags, 'staff see the bureau flags').not.toBeNull();
    const { prior_default, recent_delinquency, high_existing_emi } = flags as NonNullable<typeof flags>;
    await expect(main).toContainText(new RegExp(`Prior default\\s*${yesNo(prior_default)}`));
    await expect(main).toContainText(new RegExp(`Recent delinquency\\s*${yesNo(recent_delinquency)}`));
    await expect(main).toContainText(new RegExp(`High existing EMI\\s*${yesNo(high_existing_emi)}`));
    expect(application.decision.reason_codes.length).toBeGreaterThan(0);
    for (const reason of application.decision.reason_codes) {
      await expect(main).toContainText(reason.code);
      if (reason.internal_description) {
        await expect(main).toContainText(reason.internal_description);
      }
    }
    const pan = main.locator('dt', { hasText: 'PAN' }).locator('xpath=following-sibling::dd[1]');
    await expect(pan).toHaveText(MASKED_PAN);
    expect(application.pan_masked).toMatch(MASKED_PAN);
    await expect(main).not.toContainText('TRLPA0000K');
    await expect(main).not.toContainText('800000000000');
  });

  test('F164: Verify marks a document Verified; the Reject dialog needs a reason @AC-06', async ({ page, request }) => {
    const application = await manualReviewApplication(request);
    const [first, second] = application.documents as [DocumentRow, DocumentRow];
    await openReview(page, application);

    await page.getByRole('button', { name: `Verify ${first.label}` }).click();
    await expect(docRow(page, first.label)).toContainText('Verified');
    await expect(page.getByRole('button', { name: `Verify ${first.label}` })).toBeDisabled();
    await expect(page.getByRole('button', { name: `Reject ${first.label}` })).toBeDisabled();

    await page.getByRole('button', { name: `Reject ${second.label}` }).click();
    const dialog = page.getByRole('dialog', { name: `Reject ${second.label}` });
    const confirm = dialog.getByRole('button', { name: 'Reject document' });
    await expect(confirm).toBeDisabled();
    await dialog.getByLabel('Reason for rejection').fill('   ');
    await expect(confirm).toBeDisabled();
    await dialog.getByLabel('Reason for rejection').fill('The scan is blurred');
    await expect(confirm).toBeEnabled();
    await confirm.click();
    await expect(dialog).toBeHidden();
    await expect(docRow(page, second.label)).toContainText('Rejected');
    await expect(docRow(page, second.label)).toContainText('The scan is blurred');
  });

  test('F164: cancelling the Reject dialog leaves the document as it was', async ({ page, request }) => {
    const application = await manualReviewApplication(request);
    const [first] = application.documents as [DocumentRow];
    await openReview(page, application);
    await page.getByRole('button', { name: `Reject ${first.label}` }).click();
    const dialog = page.getByRole('dialog', { name: `Reject ${first.label}` });
    await dialog.getByRole('button', { name: 'Cancel' }).click();
    await expect(dialog).toBeHidden();
    await expect(docRow(page, first.label)).toContainText('Uploaded');
    await expect(page.getByRole('button', { name: `Verify ${first.label}` })).toBeEnabled();
  });

  test('F165: a Rejected document enables Request re-upload and keeps Approve disabled', async ({ page, request }) => {
    const application = await manualReviewApplication(request);
    await verifyAll(request, application, 1);
    const last = application.documents[application.documents.length - 1] as DocumentRow;
    await withApiSession(request, 'underwriter', async (headers) => {
      const rejected = await request.post(
        `/api/v1/applications/${application.id}/documents/${last.id}/reject`,
        { headers, data: { reason: 'Photo is cut off' } },
      );
      expect(rejected.ok()).toBe(true);
    });
    await openReview(page, application);
    await expect(decisionButton(page, 'Approve')).toBeDisabled();
    await expect(decisionButton(page, 'Request re-upload')).toBeEnabled();

    await decisionButton(page, 'Request re-upload').click();
    await expect(page.getByRole('status').filter({ hasText: /Documents pending/ })
      .or(page.locator('tl-status-chip').filter({ hasText: 'Documents pending' })).first()).toBeVisible();
    await expect(decisionButton(page, 'Request re-upload')).toBeDisabled();
  });

  test('F165: with every document Verified, Approve is enabled and moves the state to Approved', async ({ page, request }) => {
    const application = await manualReviewApplication(request);
    await openReview(page, application);
    await expect(decisionButton(page, 'Approve')).toBeDisabled();
    await expect(decisionButton(page, 'Request re-upload')).toBeDisabled();
    for (const document of application.documents) {
      await page.getByRole('button', { name: `Verify ${document.label}` }).click();
      await expect(docRow(page, document.label)).toContainText('Verified');
    }
    await expect(decisionButton(page, 'Approve')).toBeEnabled();
    await decisionButton(page, 'Approve').click();
    await expect(page.locator('tl-status-chip').filter({ hasText: 'Approved' })).toBeVisible();
    await expect(decisionButton(page, 'Approve')).toBeDisabled();
    await withApiSession(request, 'underwriter', async (headers) => {
      const response = await request.get(`/api/v1/applications/${application.id}`, { headers });
      expect(((await response.json()) as Detail).state).toBe('APPROVED');
    });
  });

  test('F165: Reject application needs a pinned-policy reason code and a comment', async ({ page, request }) => {
    const application = await manualReviewApplication(request);
    const policy = await withApiSession(request, 'underwriter', async (headers) => {
      const response = await request.get(`/api/v1/policies/${application.policy_version}`, { headers });
      return (await response.json()) as { document: { reason_codes: ReasonCode[] } };
    });
    const codes = policy.document.reason_codes;
    expect(codes.length).toBeGreaterThan(0);
    const chosen = codes[0] as ReasonCode;
    await openReview(page, application);

    await decisionButton(page, 'Reject application').click();
    const dialog = page.getByRole('dialog', { name: `Reject application ${application.id}` });
    const confirm = dialog.getByRole('button', { name: 'Reject application' });
    await expect(confirm).toBeDisabled();
    await expect(dialog.getByLabel('Reason code').locator('option')).toHaveCount(codes.length + 1);
    await dialog.getByLabel('Reason code').selectOption(chosen.code);
    await expect(confirm).toBeDisabled();
    await dialog.getByLabel('Comment').fill('Documents do not match the declared income');
    await expect(confirm).toBeEnabled();
    await confirm.click();
    await expect(dialog).toBeHidden();
    await expect(page.locator('tl-status-chip').filter({ hasText: 'Rejected' })).toBeVisible();
  });

  test('F166: keyboard operable and no serious axe violations at 1280 px', async ({ page, request }) => {
    const application = await manualReviewApplication(request);
    await signInAs(page, 'underwriter');
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);

    await page.goto(`/workbench/${application.id}`);
    await expect(page.getByRole('heading', { level: 1, name: `Application ${application.id}` })).toBeVisible();
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);

    const [first] = application.documents as [DocumentRow];
    const verify = page.getByRole('button', { name: `Verify ${first.label}` });
    await verify.focus();
    await expect(verify).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(docRow(page, first.label)).toContainText('Verified');

    const [, second] = application.documents as [DocumentRow, DocumentRow];
    const reject = page.getByRole('button', { name: `Reject ${second.label}` });
    await reject.focus();
    await page.keyboard.press('Enter');
    const dialog = page.getByRole('dialog', { name: `Reject ${second.label}` });
    await expect(dialog.getByLabel('Reason for rejection')).toBeFocused();
    await settleAnimations(page);
    await expectNoSeriousA11yViolations(page);
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await expect(reject).toBeFocused();
  });

  test('queue and review pages do not overflow horizontally at 360 px', async ({ page, request }) => {
    const application = await manualReviewApplication(request);
    await page.setViewportSize({ width: 360, height: 800 });
    await signInAs(page, 'underwriter');
    await expect(page.getByRole('heading', { level: 1, name: 'Underwriter workbench' })).toBeVisible();
    await expect(page.getByRole('row').nth(1)).toBeVisible();
    const overflow = (): Promise<number> =>
      page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(await overflow()).toBeLessThanOrEqual(0);
    await page.goto(`/workbench/${application.id}`);
    await expect(page.getByRole('heading', { level: 1, name: `Application ${application.id}` })).toBeVisible();
    expect(await overflow()).toBeLessThanOrEqual(0);
  });
});
