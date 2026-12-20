import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, type TestRequest, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { PolicyProduct, PolicyVersionDetail } from '../../core/models/policy.models';
import { POLICY_MESSAGES } from './policy-validators';
import { PolicyEditorPage } from './policy-editor.page';
import { PolicyHistoryPage } from './policy-history.page';
import { PolicyVersionViewPage } from './policy-version-view.page';
import { routes } from './policy.routes';

const PERSONAL: PolicyProduct = {
  code: 'PERSONAL',
  name: 'Personal Loan',
  min_monthly_income: '25000.00',
  min_age: 21,
  max_age: 58,
  min_amount: '50000.00',
  max_amount: '1500000.00',
  min_tenure_months: 12,
  max_tenure_months: 60,
  annual_rate: '13.50',
  auto_approve_score: 750,
  auto_reject_score: 600,
  required_documents: [{ document_type: 'ID_PROOF', label: 'ID proof' }],
};
const PRODUCTS = [PERSONAL, { ...PERSONAL, code: 'VEHICLE', name: 'Vehicle Loan' }, { ...PERSONAL, code: 'EDUCATION', name: 'Education Loan' }];

const ACTIVE: PolicyVersionDetail = {
  version: 1,
  status: 'ACTIVE',
  published_by: 'system',
  published_by_name: null,
  published_at: '2026-12-12T09:00:00Z',
  change_note: 'Initial policy',
  source: 'SEED',
  document: { schema_version: 1, products: PRODUCTS, reason_codes: [] },
};

describe('PolicyEditorPage', () => {
  let fixture: ComponentFixture<PolicyEditorPage>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting(), provideRouter([])] });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(PolicyEditorPage);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function load(active: PolicyVersionDetail = ACTIVE): void {
    http.expectOne('/api/v1/policies/active').flush(active);
    http.expectOne('/api/v1/policies/editor-metadata').flush({ required_reason_codes: [], document_types: [] });
    fixture.detectChanges();
  }

  function publishButton(): HTMLButtonElement {
    return Array.from(root.querySelectorAll<HTMLButtonElement>('button')).find(
      (button) => button.textContent?.trim() === 'Publish',
    ) as HTMLButtonElement;
  }

  function enter(id: string, value: string): void {
    const input = root.querySelector(`#${id}`) as HTMLInputElement;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('is the default route of the policy feature', () => {
    expect(routes[0]?.component).toBe(PolicyEditorPage);
    load();
  });

  it('E4-S4: the policy feature also routes the history and a read-only version', () => {
    expect(routes.map((route) => [route.path, route.component])).toEqual([
      ['', PolicyEditorPage],
      ['history', PolicyHistoryPage],
      ['versions/:version', PolicyVersionViewPage],
    ]);
    load();
  });

  it('shows a loading status, then the active version and one panel per product (AC1)', () => {
    expect(root.querySelector('[role="status"]')?.textContent).toContain('Loading');
    load();
    expect(root.querySelector('h1')?.textContent).toContain('Policy editor');
    expect(root.querySelector('.version dd')?.textContent?.trim()).toBe('v1');
    expect(root.textContent).toContain('System (seed)');
    expect(root.textContent).toContain('12 Dec 2026, 09:00 UTC');
    expect(root.querySelectorAll('tl-product-panel')).toHaveLength(PRODUCTS.length);
    expect(root.querySelectorAll('mat-expansion-panel.mat-expanded')).toHaveLength(1);
    expect(publishButton().disabled).toBe(false);
    expect(root.querySelector('.summary')?.textContent).toContain('All products pass validation');
  });

  it('names the publisher, falling back to the user id', () => {
    load({ ...ACTIVE, source: 'EDITOR', published_by: 'u-policy-manager', published_by_name: 'Priya Nair' });
    expect(root.querySelector('.ledger')?.textContent).toContain('Priya Nair');
  });

  it('falls back to the publisher id when an editor version has no display name', () => {
    load({ ...ACTIVE, source: 'EDITOR', published_by: 'u-policy-manager' });
    expect(root.querySelector('.ledger')?.textContent).toContain('u-policy-manager');
  });

  it('AC2: an inline age error disables Publish and is summarised', () => {
    load();
    enter('personal-min_age', '60');
    enter('personal-max_age', '21');
    expect(root.textContent).toContain(POLICY_MESSAGES.age);
    expect(publishButton().disabled).toBe(true);
    expect(root.querySelector('.summary')?.textContent).toContain('1 field needs attention');
    enter('vehicle-annual_rate', '0');
    expect(root.querySelector('.summary')?.textContent).toContain('2 fields need attention');
    enter('personal-max_age', '65');
    enter('vehicle-annual_rate', '9.50');
    expect(publishButton().disabled).toBe(false);
  });

  function openDialog(): HTMLElement {
    publishButton().click();
    fixture.detectChanges();
    return document.querySelector('tl-publish-dialog') as HTMLElement;
  }

  /** Confirms the dialog and returns the publish request once the dialog has closed. */
  async function confirmWith(note: string): Promise<TestRequest> {
    const dialog = openDialog();
    const textarea = dialog.querySelector('textarea') as HTMLTextAreaElement;
    textarea.value = note;
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    dialog.querySelector('form')?.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    return vi.waitFor(() => http.expectOne({ method: 'POST', url: '/api/v1/policies' }));
  }

  afterEach(() => TestBed.inject(MatDialog).closeAll());

  it('AC1: Publish opens a dialog for the next version and posts nothing until a note is confirmed', () => {
    load();
    const dialog = openDialog();
    expect(dialog.textContent).toContain('Publish new policy version');
    expect(dialog.textContent).toContain('version 2');
    dialog.querySelector('form')?.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    http.expectNone('/api/v1/policies');
    expect(document.querySelector('tl-publish-dialog')).not.toBeNull();
  });

  it('AC1: cancelling the dialog publishes nothing', () => {
    load();
    (openDialog().querySelector('button.cancel') as HTMLButtonElement).click();
    fixture.detectChanges();
    http.expectNone('/api/v1/policies');
  });

  it('AC1: confirming posts the change note and shows Published version N in a snackbar', async () => {
    load();
    const request = await confirmWith('Raise PERSONAL minimum income');
    expect((request.request.body as { change_note: string }).change_note).toBe('Raise PERSONAL minimum income');
    request.flush({ ...ACTIVE, version: 2, status: 'ACTIVE', source: 'EDITOR' });
    load({ ...ACTIVE, version: 2, source: 'EDITOR', published_by: 'u-policy-manager', published_by_name: 'Priya Nair' });
    expect(document.querySelector('simple-snack-bar, .mat-mdc-snack-bar-label')?.textContent).toContain('Published version 2');
    expect(root.querySelector('.version dd')?.textContent?.trim()).toBe('v2');
  });

  it('AC2: a 422 highlights the field on its product, opens it and lists the rest', async () => {
    load();
    (await confirmWith('Rename')).flush(
      {
        code: 'VALIDATION_ERROR',
        message: 'Invalid',
        details: {
          errors: [
            { product_code: 'VEHICLE', field: 'name', message: 'Product name must be 1 to 60 characters' },
            { product_code: null, field: 'change_note', message: 'Change note is required' },
          ],
        },
      },
      { status: 422, statusText: 'Unprocessable' },
    );
    fixture.detectChanges();
    const alert = root.querySelector('tl-error-alert')?.textContent ?? '';
    expect(alert).toContain('Publish failed: the server found 2 validation errors');
    expect(alert).toContain('Policy · change_note: Change note is required');
    const vehicle = root.querySelectorAll('tl-product-panel')[1] as HTMLElement;
    expect(vehicle.querySelector('mat-expansion-panel.mat-expanded')).not.toBeNull();
    expect(vehicle.querySelector('mat-error')?.textContent).toContain('Product name must be 1 to 60 characters');
    expect(publishButton().disabled).toBe(true);
  });

  it('reports a failed publish without a field error', async () => {
    load();
    (await confirmWith('Note')).flush({}, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Nothing was published');
    expect(publishButton().disabled).toBe(false);
  });

  it('links to the version history', () => {
    load();
    const link = Array.from(root.querySelectorAll('a')).find((a) => a.textContent?.trim() === 'History');
    expect(link?.getAttribute('href')).toBe('/policy/history');
  });

  it('offers a retry when the policy cannot be loaded', () => {
    http.expectOne('/api/v1/policies/active').flush({}, { status: 500, statusText: 'Error' });
    http.match('/api/v1/policies/editor-metadata');
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Could not load the policy');
    root.querySelector<HTMLButtonElement>('.retry')?.click();
    fixture.detectChanges();
    load();
    expect(root.querySelectorAll('tl-product-panel')).toHaveLength(PRODUCTS.length);
  });
});

const WITH_CODES: PolicyVersionDetail = {
  ...ACTIVE,
  document: {
    ...ACTIVE.document,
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
