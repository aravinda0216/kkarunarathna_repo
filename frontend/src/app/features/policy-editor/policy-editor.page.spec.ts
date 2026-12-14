import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import type { PolicyProduct, PolicyVersionDetail } from '../../core/models/policy.models';
import { POLICY_MESSAGES } from './policy-validators';
import { PolicyEditorPage } from './policy-editor.page';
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
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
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

  it('Publish checks the edited policy with the server and shows a valid result', () => {
    load();
    publishButton().click();
    fixture.detectChanges();
    expect(root.querySelector('.server-check')?.textContent).toContain('Checking');
    http.expectOne('/api/v1/policies/validate').flush({ valid: true, errors: [] });
    fixture.detectChanges();
    expect(root.querySelector('.server-check')?.textContent).toContain('ready to publish');
  });

  it('lists server validation errors', () => {
    load();
    publishButton().click();
    http.expectOne('/api/v1/policies/validate').flush({
      valid: false,
      errors: [
        { product_code: 'PERSONAL', field: 'min_age', message: POLICY_MESSAGES.age },
        { product_code: null, field: 'reason_codes', message: 'Required reason code missing: R-SCR-02' },
      ],
    });
    fixture.detectChanges();
    const alert = root.querySelector('[role="alert"]')?.textContent ?? '';
    expect(alert).toContain(`PERSONAL · min_age: ${POLICY_MESSAGES.age}`);
    expect(alert).toContain('Policy · reason_codes: Required reason code missing: R-SCR-02');
  });

  it('reports an unreachable validation service', () => {
    load();
    publishButton().click();
    http.expectOne('/api/v1/policies/validate').flush({}, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Could not check the policy');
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
