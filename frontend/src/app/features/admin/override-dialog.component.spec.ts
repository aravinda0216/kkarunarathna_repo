import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { throwError } from 'rxjs';
import { AdminApiService } from '../../core/api/admin-api.service';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { ApplicationSummary } from '../../core/models/application.models';
import { OverrideDialogComponent, type OverrideDialogData } from './override-dialog.component';

const REJECTED_APP: ApplicationSummary = {
  id: 'APP-000005',
  applicant_id: 'u-applicant-1',
  applicant_name: 'Asha Verma',
  product_code: 'PERSONAL',
  product_name: 'Personal Loan',
  amount: '200000.00',
  tenure_months: 24,
  state: 'AUTO_REJECTED',
  policy_version: 1,
  latest_outcome: 'AUTO_REJECT',
  score: 490,
  document_counts: { pending: 0, uploaded: 0, verified: 0, rejected: 0, total: 0 },
  submitted_at: '2026-12-10T09:00:00Z',
  updated_at: '2026-12-10T09:00:00Z',
};

const POLICY = {
  version: 1,
  status: 'ACTIVE',
  document: {
    schema_version: 1,
    products: [],
    reason_codes: [
      { code: 'R-SCR-01', internal_description: 'Credit score below the auto-reject cut-off', customer_message: 'm' },
      { code: 'O-OVR-01', internal_description: 'Override: compensating factors', customer_message: 'm' },
    ],
  },
};

describe('OverrideDialogComponent', () => {
  let fixture: ComponentFixture<OverrideDialogComponent>;
  let http: HttpTestingController;
  let root: HTMLElement;
  const close = vi.fn();

  beforeEach(() => {
    close.mockReset();
    const data: OverrideDialogData = { application: REJECTED_APP };
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
        { provide: MAT_DIALOG_DATA, useValue: data },
        { provide: MatDialogRef, useValue: { close } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(OverrideDialogComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  const confirm = (): HTMLButtonElement => root.querySelector('button[type="submit"]') as HTMLButtonElement;

  function loadPolicy(): void {
    http.expectOne('/api/v1/policies/1').flush(POLICY);
    fixture.detectChanges();
  }

  function fill(code: string, comment: string): void {
    const select = root.querySelector('select') as HTMLSelectElement;
    select.value = code;
    select.dispatchEvent(new Event('change'));
    const area = root.querySelector('textarea') as HTMLTextAreaElement;
    area.value = comment;
    area.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('summarises the application and its pinned policy version', () => {
    loadPolicy();
    const text = root.textContent ?? '';
    expect(text).toContain('APP-000005');
    expect(text).toContain('Asha Verma');
    expect(text).toContain('Auto reject');
    expect(text).toContain('v1');
  });

  it('offers the reason codes of the pinned policy version (AC3)', () => {
    loadPolicy();
    const options = Array.from(root.querySelectorAll('select option')).map((o) => (o as HTMLOptionElement).value);
    expect(options).toEqual(['', 'R-SCR-01', 'O-OVR-01']);
  });

  it('keeps Confirm disabled until a reason code and a 10+ character comment are given (AC3)', () => {
    loadPolicy();
    expect(confirm().disabled).toBe(true);
    fill('O-OVR-01', 'too short');
    expect(confirm().disabled).toBe(true);
    expect(root.querySelector('.count')?.textContent).toContain('9 / 10');
    fill('', 'Salary credit history verified');
    expect(confirm().disabled).toBe(true);
    fill('O-OVR-01', '   short    ');
    expect(confirm().disabled).toBe(true);
    fill('O-OVR-01', 'Salary credit history verified');
    expect(confirm().disabled).toBe(false);
  });

  it('keeps Confirm disabled and shows an alert when the policy cannot be loaded', () => {
    http.expectOne('/api/v1/policies/1').flush({}, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('reason codes');
    expect(confirm().disabled).toBe(true);
  });

  it('posts the trimmed override and closes with the result (AC4)', () => {
    loadPolicy();
    fill('O-OVR-01', '  Salary credit history verified  ');
    confirm().click();
    const request = http.expectOne('/api/v1/admin/applications/APP-000005/override');
    expect(request.request.body).toEqual({ reason_code: 'O-OVR-01', comment: 'Salary credit history verified' });
    const result = { id: 'APP-000005', state: 'OVERRIDDEN', override: { id: 'OVR-1' } };
    request.flush(result);
    expect(close).toHaveBeenCalledWith(result);
  });

  it('shows the server message and stays open when the override is refused', () => {
    loadPolicy();
    fill('O-OVR-01', 'Salary credit history verified');
    confirm().click();
    http
      .expectOne('/api/v1/admin/applications/APP-000005/override')
      .flush({ code: 'INVALID_STATE', message: 'Application is not auto-rejected', details: {} }, { status: 409, statusText: 'Conflict' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Application is not auto-rejected');
    expect(close).not.toHaveBeenCalled();
  });

  it('shows field errors and sends nothing when the invalid form is submitted', () => {
    loadPolicy();
    (root.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    const text = root.textContent ?? '';
    expect(text).toContain('Choose a reason code');
    expect(text).toContain('Enter at least 10 characters');
    http.expectNone('/api/v1/admin/applications/APP-000005/override');
    expect(close).not.toHaveBeenCalled();
  });

  it('shows a generic message when the override fails without an API error', () => {
    loadPolicy();
    fill('O-OVR-01', 'Salary credit history verified');
    vi.spyOn(TestBed.inject(AdminApiService), 'override').mockReturnValue(throwError(() => new Error('boom')));
    confirm().click();
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('The override could not be recorded. Try again.');
    expect(close).not.toHaveBeenCalled();
  });
});
