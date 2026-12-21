import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { PolicyVersionDetail } from '../../core/models/policy.models';
import { PolicyEditorPage } from './policy-editor.page';
import { SEED_ACTIVE, PRODUCTS } from './policy-editor.page.fixtures';

const WITH_CODES: PolicyVersionDetail = {
  ...SEED_ACTIVE,
  document: {
    ...SEED_ACTIVE.document,
    reason_codes: [
      { code: 'A-OK-01', internal_description: 'All rules passed', customer_message: 'Good news' },
      { code: 'R-DOC-01', internal_description: 'Document failed', customer_message: 'Not verified' },
    ],
  },
};

describe('PolicyEditorPage reason codes and add product (E4-S3)', () => {
  let http: HttpTestingController;
  let harness: RouterTestingHarness;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
        provideRouter([{ path: 'policy', component: PolicyEditorPage }]),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
  });

  afterEach(() => http.verify());

  function page(): HTMLElement {
    return harness.routeNativeElement as HTMLElement;
  }

  async function open(url: string): Promise<void> {
    await harness.navigateByUrl(url, PolicyEditorPage);
    http.expectOne('/api/v1/policies/active').flush(WITH_CODES);
    http.expectOne('/api/v1/policies/editor-metadata').flush({ required_reason_codes: ['A-OK-01'], document_types: [] });
    harness.detectChanges();
  }

  function button(text: string): HTMLButtonElement {
    return Array.from(page().querySelectorAll<HTMLButtonElement>('button')).find((b) => b.textContent?.includes(text)) as HTMLButtonElement;
  }

  it('AC1: ?tab=reason-codes shows the reason-code table instead of the product panels', async () => {
    await open('/policy?tab=reason-codes');
    expect(page().querySelector('tl-reason-codes-table')).not.toBeNull();
    expect(page().querySelector('tl-product-panel')).toBeNull();
    expect(page().querySelectorAll('tl-reason-codes-table tbody tr')).toHaveLength(2);
    expect(page().querySelector('a[aria-current="page"]')?.textContent?.trim()).toBe('Reason codes');
  });

  it('AC1: an emptied message disables Publish on any tab', async () => {
    await open('/policy?tab=reason-codes');
    const area = page().querySelector('textarea[aria-label="Customer message for R-DOC-01"]') as HTMLTextAreaElement;
    area.value = '';
    area.dispatchEvent(new Event('input'));
    harness.detectChanges();
    expect(button('Publish').disabled).toBe(true);
    expect(page().querySelector('.summary')?.textContent).toContain('1 field needs attention');
  });

  it('AC2: deleting a code goes through the store and keeps the required one', async () => {
    await open('/policy?tab=reason-codes');
    (page().querySelector('button[data-delete="R-DOC-01"]') as HTMLButtonElement).click();
    harness.detectChanges();
    expect(page().querySelectorAll('tl-reason-codes-table tbody tr')).toHaveLength(1);
    expect((page().querySelector('button[data-delete="A-OK-01"]') as HTMLButtonElement).disabled).toBe(true);
  });

  it('AC3: Add product opens an empty, expanded product with its code field focused', async () => {
    await open('/policy');
    button('Add product').click();
    harness.detectChanges();
    await vi.waitFor(() => expect(document.activeElement?.closest('.new-product-code')).not.toBeNull());
    const panels = page().querySelectorAll('tl-product-panel');
    expect(panels).toHaveLength(PRODUCTS.length + 1);
    const added = panels[PRODUCTS.length] as HTMLElement;
    expect(added.querySelector('mat-expansion-panel.mat-expanded')).not.toBeNull();
    expect(added.textContent).toContain('New product');
    expect(button('Publish').disabled).toBe(true);
  });

  it('AC3: a product code that duplicates an existing one shows Product code must be unique', async () => {
    await open('/policy');
    button('Add product').click();
    harness.detectChanges();
    const input = page().querySelector('.new-product-code input') as HTMLInputElement;
    input.value = 'PERSONAL';
    input.dispatchEvent(new Event('input'));
    harness.detectChanges();
    expect(page().querySelector('.new-product-code mat-error')?.textContent).toContain('Product code must be unique');
  });
});
