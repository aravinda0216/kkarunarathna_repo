import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { PolicyProduct, PolicyVersionDetail } from '../../core/models/policy.models';
import { PolicyVersionViewPage } from './policy-version-view.page';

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
const V1: PolicyVersionDetail = {
  version: 1,
  status: 'SUPERSEDED',
  published_by: 'system',
  published_by_name: null,
  published_at: '2026-12-12T09:00:00Z',
  change_note: 'Initial policy loaded from policy-v1.json',
  source: 'SEED',
  document: { schema_version: 1, products: [PERSONAL, { ...PERSONAL, code: 'VEHICLE', name: 'Vehicle Loan' }], reason_codes: [] },
};

describe('PolicyVersionViewPage', () => {
  let fixture: ComponentFixture<PolicyVersionViewPage>;
  let http: HttpTestingController;
  let root: HTMLElement;

  function open(version: string): void {
    fixture = TestBed.createComponent(PolicyVersionViewPage);
    fixture.componentRef.setInput('version', version);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  }

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting(), provideRouter([])],
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  function flush(detail: PolicyVersionDetail = V1): void {
    http.expectOne(`/api/v1/policies/${detail.version}`).flush(detail);
    fixture.detectChanges();
  }

  it('AC4: shows a superseded version read-only, with no Publish button and no editing controls', () => {
    open('1');
    expect(root.querySelector('[role="status"]')?.textContent).toContain('Loading version 1');
    flush();
    expect(root.querySelector('.banner h2')?.textContent).toContain('Version 1 (Superseded): read-only');
    expect(root.querySelector('.banner')?.textContent).toContain('System (seed)');
    expect(root.querySelector('.banner')?.textContent).toContain('12 Dec 2026, 09:00 UTC');
    expect(root.querySelector('.banner')?.textContent).toContain('Initial policy loaded from policy-v1.json');
    expect(root.querySelectorAll('tl-product-panel')).toHaveLength(2);
    const inputs = Array.from(root.querySelectorAll('input'));
    expect(inputs.length).toBeGreaterThan(0);
    expect(inputs.every((input) => input.readOnly)).toBe(true);
    expect((root.querySelector('#personal-min_age') as HTMLInputElement).value).toBe('21');
    const buttons = Array.from(root.querySelectorAll('button')).map((b) => b.textContent?.trim());
    expect(buttons).not.toContain('Publish');
    expect(root.querySelector('.publish-bar')).toBeNull();
  });

  it('links back to the history', () => {
    open('1');
    flush();
    const back = root.querySelector('a.back');
    expect(back?.getAttribute('href')).toBe('/policy/history');
  });

  it('points the active version at the editor', () => {
    open('2');
    flush({ ...V1, version: 2, status: 'ACTIVE' });
    expect(root.querySelector('.banner')?.textContent).toContain('This is the active version');
    expect(root.querySelector('.banner a')?.getAttribute('href')).toBe('/policy');
  });

  it('reports an unknown version', () => {
    open('99');
    http.expectOne('/api/v1/policies/99').flush({ code: 'NOT_FOUND', message: 'nope', details: {} }, { status: 404, statusText: 'Not Found' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Version not found');
  });

  it('does not call the API for a version that is not a positive integer', () => {
    open('abc');
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Version not found');
  });

  it('offers a retry on a server failure', () => {
    open('1');
    http.expectOne('/api/v1/policies/1').flush({}, { status: 500, statusText: 'Error' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Could not load the version');
    root.querySelector<HTMLButtonElement>('.retry')?.click();
    flush();
    expect(root.querySelectorAll('tl-product-panel')).toHaveLength(2);
  });
});
