import { expect, type APIRequestContext, type Browser, type BrowserContext, type Locator, type Page } from '@playwright/test';
import { SEEDED_IDENTITIES, signInAs, withApiSession, type IdentityKey } from './auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from './axe';

/** Target viewports (E11-S4 AC5): applicant screens at 360 px, staff screens at 1280 px. */
const APPLICANT_VIEWPORT = { width: 360, height: 800 };
const STAFF_VIEWPORT = { width: 1280, height: 800 };

export const PDF = { name: 'document.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 e2e') };
export const PAN = 'TRLPA0000K';
export const AADHAAR = '800000000000';

export interface Session {
  readonly context: BrowserContext;
  readonly page: Page;
}

export interface CatalogueProduct {
  product_code: string;
  product_name: string;
  min_amount: string;
  min_tenure_months: number;
}

const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '[::1]']);

/**
 * The journeys sign in as seeded users and mutate global state (policy version, business date), so
 * they refuse to run against a non-local E2E_BASE_URL unless E2E_ALLOW_REMOTE=1 is set explicitly.
 */
export function assertSafeBaseUrl(baseURL: string | undefined, allowRemote = process.env['E2E_ALLOW_REMOTE']): void {
  if (!baseURL || allowRemote === '1') return;
  if (!LOCAL_HOSTS.has(new URL(baseURL).hostname)) {
    throw new Error(
      `Refusing to run journeys against non-local ${baseURL}: they change global state. Set E2E_ALLOW_REMOTE=1 to override.`,
    );
  }
}

/** Opens a fresh browser context at the role's target viewport and signs in through /sign-in. */
export async function openAs(browser: Browser, baseURL: string | undefined, key: IdentityKey): Promise<Session> {
  assertSafeBaseUrl(baseURL);
  const viewport = SEEDED_IDENTITIES[key].role === 'APPLICANT' ? APPLICANT_VIEWPORT : STAFF_VIEWPORT;
  const context = await browser.newContext({ baseURL, viewport });
  const page = await context.newPage();
  await signInAs(page, key);
  return { context, page };
}

/** Scans the screen currently shown: no page-level horizontal scroll and no serious or critical axe violations. */
export async function scanScreen(page: Page): Promise<void> {
  await settleAnimations(page);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow, 'no page-level horizontal scroll').toBeLessThanOrEqual(0);
  await expectNoSeriousA11yViolations(page);
}

export async function catalogueProduct(request: APIRequestContext, code: string): Promise<CatalogueProduct> {
  return withApiSession(request, 'applicant', async (headers) => {
    const response = await request.get('/api/v1/catalogue', { headers });
    expect(response.ok()).toBe(true);
    const { products } = (await response.json()) as { products: CatalogueProduct[] };
    const product = products.find((item) => item.product_code === code);
    expect(product, `catalogue offers ${code}`).toBeDefined();
    return product as CatalogueProduct;
  });
}

/** Fills the Apply form with the seeded applicant's identity at the product's minimum amount and tenure. */
export async function fillApplication(page: Page, product: CatalogueProduct, income: string): Promise<void> {
  await page.getByLabel('Loan amount').fill(product.min_amount.split('.')[0] ?? '');
  await page.getByLabel('Tenure (months)').fill(String(product.min_tenure_months));
  await page.getByLabel('Monthly income (take-home)').fill(income);
  await page.getByLabel('PAN', { exact: true }).fill(PAN);
  await page.getByLabel('Aadhaar number').fill(AADHAAR);
}

export async function chooseProduct(page: Page, product: CatalogueProduct): Promise<void> {
  await page.getByRole('button', { name: `Apply for ${product.product_name}` }).click();
  await expect(page.getByRole('heading', { level: 1, name: `Apply: ${product.product_name}` })).toBeVisible();
}

/** Reads the application id from the receipt shown after a successful submission. */
export async function receiptId(page: Page): Promise<string> {
  await expect(page.getByRole('heading', { level: 1, name: 'Application submitted' })).toBeVisible();
  const id = page.locator('dt', { hasText: 'Application ID' }).locator('xpath=following-sibling::dd[1]');
  return (await id.innerText()).trim();
}

/** The Policy editor expansion panel for a product code. */
export function productPanel(page: Page, code: string): Locator {
  return page.locator('mat-expansion-panel').filter({ has: page.locator('.code').getByText(code, { exact: true }) });
}

export async function expandPanel(page: Page, code: string): Promise<Locator> {
  const scope = productPanel(page, code);
  const header = scope.locator('mat-expansion-panel-header');
  if ((await header.getAttribute('aria-expanded')) !== 'true') {
    await header.click();
  }
  await expect(header).toHaveAttribute('aria-expanded', 'true');
  return scope;
}

/** Takes a fresh application through intake, documents, approval and disbursement; returns the ACTIVE loan id. */
export async function provisionActiveLoan(request: APIRequestContext, product: CatalogueProduct): Promise<string> {
  const created = await withApiSession(request, 'applicant', async (headers) => {
    const response = await request.post('/api/v1/applications', {
      headers,
      data: {
        product_code: product.product_code,
        amount: product.min_amount,
        tenure_months: product.min_tenure_months,
        declared_monthly_income: '500000.00',
        date_of_birth: '1991-04-12',
        pan: PAN,
        aadhaar: AADHAAR,
      },
    });
    expect(response.status()).toBe(201);
    const application = (await response.json()) as { id: string; documents: { id: string }[] };
    for (const document of application.documents) {
      const upload = await request.post(`/api/v1/applications/${application.id}/documents/${document.id}/upload`, {
        headers,
        multipart: { file: PDF },
      });
      expect(upload.ok()).toBe(true);
    }
    return application;
  });
  await withApiSession(request, 'underwriter', async (headers) => {
    for (const document of created.documents) {
      const verified = await request.post(`/api/v1/applications/${created.id}/documents/${document.id}/verify`, { headers });
      expect(verified.ok()).toBe(true);
    }
    expect((await request.post(`/api/v1/applications/${created.id}/approve`, { headers })).ok()).toBe(true);
  });
  const loanId = await pendingLoanId(request, created.id);
  await withApiSession(request, 'operations', async (headers) => {
    const disbursed = await request.post(`/api/v1/loans/${loanId}/disburse`, { headers, data: { funding_source: 'NEFT-STUB' } });
    expect(disbursed.status()).toBe(201);
  });
  return loanId;
}

/** The id of the APPROVED loan for `applicationId` that is awaiting disbursement. */
export async function pendingLoanId(request: APIRequestContext, applicationId: string): Promise<string> {
  return withApiSession(request, 'operations', async (headers) => {
    const response = await request.get('/api/v1/disbursements/pending?limit=100', { headers });
    const { items } = (await response.json()) as { items: { id: string; application_id: string }[] };
    const loan = items.find((item) => item.application_id === applicationId);
    expect(loan, 'the approved loan awaits disbursement').toBeDefined();
    return loan?.id ?? '';
  });
}
