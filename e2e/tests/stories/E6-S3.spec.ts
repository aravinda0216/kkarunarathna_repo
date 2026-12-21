import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import { signInAs, withApiSession } from '../../fixtures/auth.fixture';
import { expectNoSeriousA11yViolations, settleAnimations } from '../../fixtures/axe';

interface Product {
  product_code: string;
  product_name: string;
  min_amount: string;
  max_amount: string;
  min_tenure_months: number;
  max_tenure_months: number;
  min_monthly_income: string;
  annual_rate: string;
  required_documents: { document_type: string; label: string }[];
}

// Seeded applicant 1 (backend/seed/users.json): the API checks identity numbers against the profile.
const PAN = 'TRLPA0000K';
const AADHAAR = '800000000000';
const PDF = { name: 'document.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4 e2e') };

/** '1500000.00' -> '₹15,00,000.00' (Indian grouping), computed independently of the app's pipe. */
function inr(value: string): string {
  const [whole = '0', fraction = '00'] = value.split('.');
  const head = whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ',');
  const grouped = whole.length > 3 ? `${head},${whole.slice(-3)}` : whole;
  return `₹${grouped}.${fraction.padEnd(2, '0')}`;
}

async function catalogue(request: APIRequestContext): Promise<Product[]> {
  return withApiSession(request, 'applicant', async (headers) => {
    const response = await request.get('/api/v1/catalogue', { headers });
    expect(response.ok()).toBe(true);
    return ((await response.json()) as { products: Product[] }).products;
  });
}

async function chooseProduct(page: Page, product: Product): Promise<void> {
  await page.getByRole('button', { name: `Apply for ${product.product_name}` }).click();
  await expect(page.getByRole('heading', { level: 1, name: `Apply: ${product.product_name}` })).toBeVisible();
}

async function fillApplication(page: Page, product: Product, income = '500000'): Promise<void> {
  await page.getByLabel('Loan amount').fill(String(Number(product.min_amount.split('.')[0])));
  await page.getByLabel('Tenure (months)').fill(String(product.min_tenure_months));
  await page.getByLabel('Monthly income (take-home)').fill(income);
  await page.getByLabel('PAN', { exact: true }).fill(PAN);
  await page.getByLabel('Aadhaar number').fill(AADHAAR);
}

async function expectNoHorizontalScroll(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
}

async function expectAccessibleWithoutOverflow(page: Page): Promise<void> {
  await settleAnimations(page);
  await expectNoHorizontalScroll(page);
  await expectNoSeriousA11yViolations(page);
}

test.describe('E6-S3 applicant Apply screen', () => {
  let products: Product[];
  let first: Product;

  test.beforeEach(async ({ page, request }) => {
    products = await catalogue(request);
    expect(products.length).toBeGreaterThan(0);
    first = products[0] as Product;
    await signInAs(page, 'applicant');
    await expect(page.getByRole('heading', { level: 1, name: 'Choose a loan' })).toBeVisible();
  });

  test('F134: one card per catalogue product with Indian-grouped money @AC-01', async ({ page }) => {
    const cards = page.getByRole('article');
    await expect(cards).toHaveCount(products.length);
    for (const product of products) {
      const card = page.getByRole('article', { name: product.product_name });
      await expect(card).toContainText(`${product.annual_rate}%`);
      await expect(card).toContainText(`${inr(product.min_amount)} - ${inr(product.max_amount)}`);
      await expect(card).toContainText(`${product.min_tenure_months} - ${product.max_tenure_months} months`);
      await expect(card).toContainText(inr(product.min_monthly_income));
    }
    await expect(page.getByText('₹50,000.00 - ₹15,00,000.00').first()).toBeVisible();
  });

  test('F135: the form and checklist appear; out-of-range values warn without blocking Submit @AC-02', async ({ page }) => {
    await chooseProduct(page, first);
    for (const label of ['Loan amount', 'Tenure (months)', 'Monthly income (take-home)', 'Date of birth', 'PAN', 'Aadhaar number']) {
      await expect(page.getByLabel(label)).toBeVisible();
    }
    const checklist = page.getByRole('region', { name: 'Documents you will need' });
    for (const document of first.required_documents) {
      await expect(checklist).toContainText(document.label);
    }

    await page.getByLabel('Loan amount').fill(String(Number(first.max_amount.split('.')[0]) + 100000));
    await page.getByLabel('Tenure (months)').fill(String(first.max_tenure_months + 12));
    await expect(page.getByText(/amount is outside the range/i)).toBeVisible();
    await expect(page.getByText(/tenure is outside the range/i)).toBeVisible();
    await expect(page.getByRole('button', { name: 'Submit application' })).toBeEnabled();
    await expect(page.getByRole('alert')).toHaveCount(0);
  });

  test('F136: a 422 POLICY_VIOLATION shows the customer message in an alert and keeps the values @AC-05', async ({ page }) => {
    await chooseProduct(page, first);
    await fillApplication(page, first, '1.00');
    await page.getByRole('button', { name: 'Submit application' }).click();

    const alert = page.getByRole('alert');
    await expect(alert).toBeVisible();
    await expect(alert).toContainText('Your monthly income is below the minimum required for this product.');
    await expect(alert).not.toContainText('R-INC-01');
    await expect(page.getByLabel('Loan amount')).toHaveValue(String(Number(first.min_amount.split('.')[0])));
    await expect(page.getByLabel('Monthly income (take-home)')).toHaveValue('1.00');
    await expect(page.getByLabel('PAN', { exact: true })).toHaveValue(PAN);
    await expectAccessibleWithoutOverflow(page);
  });

  test('F137: success shows the decision, masked identifiers and uploads turn to Uploaded', async ({ page }) => {
    await chooseProduct(page, first);
    await fillApplication(page, first);
    await page.getByRole('button', { name: 'Submit application' }).click();

    await expect(page.getByRole('heading', { level: 1, name: 'Application submitted' })).toBeVisible();
    await expect(page.getByRole('region', { name: 'Decision' })).toBeVisible();
    await expect(page.getByText('XXXXX0000X')).toBeVisible();
    await expect(page.getByText(PAN)).toHaveCount(0);
    await expect(page.getByText(AADHAAR)).toHaveCount(0);

    const uploads = page.getByRole('button', { name: /^Upload / });
    const pending = await uploads.count();
    expect(pending).toBeGreaterThan(0);
    const target = page.locator('li.doc').filter({ has: page.getByRole('button', { name: /^Upload / }) }).first();
    const label = (await target.locator('.doc-label').innerText()).trim();
    await target.locator('input[type="file"]').setInputFiles(PDF);

    const row = page.locator('li.doc').filter({ hasText: label });
    await expect(row.locator('.chip-text')).toHaveText('Uploaded');
    await expect(page.getByRole('button', { name: /^Upload / })).toHaveCount(pending - 1);
    await expectAccessibleWithoutOverflow(page);
  });

  test('F138: no horizontal scroll and no serious axe violations on the catalogue and the form', async ({ page }) => {
    await expectAccessibleWithoutOverflow(page);
    await chooseProduct(page, first);
    await page.getByLabel('Loan amount').fill(String(Number(first.max_amount.split('.')[0]) + 100000));
    await expect(page.getByText(/amount is outside the range/i)).toBeVisible();
    await expectAccessibleWithoutOverflow(page);
    await page.getByRole('button', { name: 'Submit application' }).click();
    await expect(page.getByText('Enter your PAN')).toBeVisible();
    await expectAccessibleWithoutOverflow(page);
  });
});
