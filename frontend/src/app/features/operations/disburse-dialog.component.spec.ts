import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { throwError } from 'rxjs';
import { LoansApiService } from '../../core/api/loans-api.service';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { LoanSummary } from '../../core/models/loan.models';
import { DisburseDialogComponent, type DisburseDialogData } from './disburse-dialog.component';

const LOAN: LoanSummary = {
  id: 'LN-000006',
  application_id: 'APP-000015',
  applicant_id: 'u-applicant-1',
  applicant_name: 'Asha Verma',
  product_code: 'PERSONAL',
  product_name: 'Personal Loan',
  approved_amount: '250000.00',
  annual_rate: '13.50',
  tenure_months: 24,
  emi: '11957.00',
  outstanding_principal: '250000.00',
  outstanding_interest: '0.00',
  dpd: 0,
  bucket: 'CURRENT',
  state: 'APPROVED',
  approved_on: '2026-12-12',
  disbursed_on: null,
  next_due_date: null,
  total_overdue: '0.00',
};

describe('DisburseDialogComponent', () => {
  let fixture: ComponentFixture<DisburseDialogComponent>;
  let http: HttpTestingController;
  let root: HTMLElement;
  const close = vi.fn();

  beforeEach(() => {
    close.mockReset();
    const data: DisburseDialogData = { loan: LOAN, businessDate: '2026-12-12' };
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
        { provide: MAT_DIALOG_DATA, useValue: data },
        { provide: MatDialogRef, useValue: { close } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(DisburseDialogComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function select(value: string): void {
    const element = root.querySelector('select') as HTMLSelectElement;
    element.value = value;
    element.dispatchEvent(new Event('change'));
    fixture.detectChanges();
  }

  function confirm(): void {
    (root.querySelector('button[type="submit"]') as HTMLButtonElement).click();
    fixture.detectChanges();
  }

  it('shows the loan, a read-only release amount in rupees, and the three funding sources (AC2)', () => {
    expect(root.querySelector('h2')?.textContent).toContain('LN-000006');
    const amount = root.querySelector('input[readonly]') as HTMLInputElement;
    expect(amount.value).toBe('₹2,50,000.00');
    expect(amount.getAttribute('aria-readonly')).toBe('true');
    const options = Array.from(root.querySelectorAll('select option')).map((o) => o.textContent?.trim());
    expect(options).toEqual(['Choose a funding source', 'NEFT-STUB', 'RTGS-STUB', 'IMPS-STUB']);
  });

  it('requires a funding source before it calls the API', () => {
    confirm();
    http.expectNone('/api/v1/loans/LN-000006/disburse');
    expect(root.querySelector('mat-error')?.textContent).toContain('Choose a funding source');
    expect(close).not.toHaveBeenCalled();
  });

  it('posts the funding source and closes with the result on success (AC3)', () => {
    select('RTGS-STUB');
    confirm();
    const request = http.expectOne('/api/v1/loans/LN-000006/disburse');
    expect(request.request.body).toEqual({ funding_source: 'RTGS-STUB' });
    const result = {
      disbursement: { id: 'DSB-000007', reference: 'RTGS-STUB-000007' },
      loan_state: 'ACTIVE',
      application_state: 'ACTIVE',
    };
    request.flush(result, { status: 201, statusText: 'Created' });
    expect(close).toHaveBeenCalledWith({ kind: 'done', result });
  });

  it('closes with a conflict outcome on 409 INVALID_STATE so the list can refresh', () => {
    select('NEFT-STUB');
    confirm();
    http
      .expectOne('/api/v1/loans/LN-000006/disburse')
      .flush({ code: 'INVALID_STATE', message: 'Loan already disbursed', details: {} }, { status: 409, statusText: 'Conflict' });
    expect(close).toHaveBeenCalledWith({ kind: 'conflict', message: 'Loan already disbursed' });
  });

  it('shows a generic message and stays open when the failure is not an API error', () => {
    select('NEFT-STUB');
    vi.spyOn(TestBed.inject(LoansApiService), 'disburse').mockReturnValue(throwError(() => new Error('boom')));
    confirm();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('The disbursement could not be recorded. Try again.');
    expect(close).not.toHaveBeenCalled();
  });
});
