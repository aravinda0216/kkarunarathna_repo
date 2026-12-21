import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { throwError } from 'rxjs';
import { LoansApiService } from '../../core/api/loans-api.service';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { LoanSummary, RepaymentResult } from '../../core/models/loan.models';
import { LoanRepaymentPanelComponent } from './loan-repayment-panel.component';

function loan(id: string, name: string, overrides: Partial<LoanSummary> = {}): LoanSummary {
  return {
    id,
    application_id: 'APP-000008',
    applicant_id: 'u-applicant-2',
    applicant_name: name,
    product_code: 'VEHICLE',
    product_name: 'Vehicle Loan',
    approved_amount: '800000.00',
    annual_rate: '9.50',
    tenure_months: 60,
    emi: '16801.49',
    outstanding_principal: '800000.00',
    outstanding_interest: '6333.33',
    dpd: 14,
    bucket: 'DPD_30',
    state: 'ACTIVE',
    approved_on: '2026-01-01',
    disbursed_on: '2026-01-02',
    next_due_date: '2026-11-28',
    total_overdue: '16801.49',
    ...overrides,
  };
}

const LOANS = [loan('LN-000002', 'Rohan Mehta'), loan('LN-000001', 'Asha Verma', { bucket: 'CURRENT', outstanding_principal: '465587.84', next_due_date: '2027-01-03' })];
const isList = (r: { url: string }): boolean => r.url === '/api/v1/loans';

function posted(overrides: Partial<RepaymentResult> = {}): RepaymentResult {
  return {
    repayment: {
      id: 'RPY-000012',
      loan_id: 'LN-000002',
      amount: '16801.49',
      interest_allocated: '6333.33',
      principal_allocated: '10468.16',
      excess_to_principal: '0.00',
      posted_by: 'u-operations',
      posted_by_role: 'OPERATIONS',
      business_date: '2026-12-12',
      posted_at: '2026-12-12T09:00:00Z',
    },
    outstanding_principal: '789531.84',
    outstanding_interest: '0.00',
    dpd: 0,
    bucket: 'CURRENT',
    loan_state: 'ACTIVE',
    next_due_date: '2026-12-28',
    total_overdue: '0.00',
    ...overrides,
  };
}

describe('LoanRepaymentPanelComponent', () => {
  let fixture: ComponentFixture<LoanRepaymentPanelComponent>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(LoanRepaymentPanelComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function flushList(items: LoanSummary[] = LOANS): void {
    const request = http.expectOne(isList);
    expect(request.request.params.getAll('status')).toEqual(['ACTIVE']);
    request.flush({ items, total: items.length, limit: 50, offset: 0 });
    fixture.detectChanges();
  }

  const rows = (): HTMLTableRowElement[] => Array.from(root.querySelectorAll('tbody tr'));
  const amount = (): HTMLInputElement => root.querySelector('input[inputmode="decimal"]') as HTMLInputElement;
  const post = (): HTMLButtonElement => root.querySelector('button[type="submit"].post') as HTMLButtonElement;

  function select(index: number): void {
    (rows()[index]?.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();
  }

  function type(value: string): void {
    amount().value = value;
    amount().dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('lists ACTIVE loans with principal, bucket and next due date (AC3)', () => {
    flushList();
    expect(rows()).toHaveLength(2);
    const first = rows()[0]?.textContent ?? '';
    expect(first).toContain('LN-000002');
    expect(first).toContain('Rohan Mehta');
    expect(first).toContain('₹8,00,000.00');
    expect(first).toContain('DPD-30');
    expect(first).toContain('28 Nov 2026');
    expect(rows()[1]?.textContent).toContain('Current');
  });

  it('searches by the typed text and says so when nothing matches', () => {
    flushList();
    const search = root.querySelector('input[type="search"]') as HTMLInputElement;
    search.value = 'Rohan';
    search.dispatchEvent(new Event('input'));
    (root.querySelector('form[role="search"]') as HTMLFormElement).dispatchEvent(new Event('submit'));
    const request = http.expectOne(isList);
    expect(request.request.params.get('q')).toBe('Rohan');
    request.flush({ items: [], total: 0, limit: 50, offset: 0 });
    fixture.detectChanges();
    expect(root.querySelector('table')).toBeNull();
    expect(root.textContent).toContain('No ACTIVE loans match "Rohan"');
  });

  it('shows an alert with a retry when the list cannot be loaded', () => {
    http.expectOne(isList).flush({}, { status: 500, statusText: 'x' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
  });

  it('offers no repayment form until a loan is selected', () => {
    flushList();
    expect(amount()).toBeNull();
    select(0);
    expect(root.textContent).toContain('Repayment for LN-000002');
    expect(post().disabled).toBe(true);
  });

  it.each([
    ['', 'Enter an amount'],
    ['0', 'greater than 0'],
    ['-5', 'greater than 0'],
    ['10.001', 'at most 2 decimal places'],
  ])('rejects %j inline and keeps Post disabled (AC4)', (value, message) => {
    flushList();
    select(0);
    type('5');
    type(value);
    expect(post().disabled).toBe(true);
    expect(root.querySelector('mat-error')?.textContent).toContain(message);
  });

  it('posts the 2 dp amount and shows allocation, new principal and bucket; the row follows (AC3)', () => {
    flushList();
    select(0);
    type('16801.5');
    expect(post().disabled).toBe(false);
    post().click();
    const request = http.expectOne('/api/v1/loans/LN-000002/repayments');
    expect(request.request.body).toEqual({ amount: '16801.50' });
    request.flush(posted());
    fixture.detectChanges();

    const text = root.querySelector('.result')?.textContent ?? '';
    expect(text).toContain('Interest allocated');
    expect(text).toContain('₹6,333.33');
    expect(text).toContain('Principal allocated');
    expect(text).toContain('₹10,468.16');
    expect(text).toContain('₹7,89,531.84');
    expect(text).toContain('Current');
    expect(text).toContain('was DPD-30');
    expect(rows()[0]?.textContent).toContain('₹7,89,531.84');
    expect(rows()[0]?.textContent).toContain('Current');
    expect(amount().value).toBe('');
  });

  it('drops a loan from the list when the repayment closes it', () => {
    flushList();
    select(0);
    type('816801.49');
    post().click();
    http.expectOne('/api/v1/loans/LN-000002/repayments').flush(posted({ loan_state: 'CLOSED', outstanding_principal: '0.00', next_due_date: null }));
    fixture.detectChanges();
    expect(rows()).toHaveLength(1);
    expect(root.querySelector('.result')?.textContent).toContain('₹0.00');
  });

  it('shows the server message when posting fails and keeps the typed amount', () => {
    flushList();
    select(0);
    type('50');
    post().click();
    http.expectOne('/api/v1/loans/LN-000002/repayments').flush({ code: 'VALIDATION_ERROR', message: 'Amount exceeds payoff' }, { status: 422, statusText: 'x' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Amount exceeds payoff');
    expect(amount().value).toBe('50');
    expect(post().disabled).toBe(false);
  });

  it('reload() fetches the current search again', () => {
    flushList();
    fixture.componentInstance.reload();
    flushList([LOANS[0] as LoanSummary]);
    expect(rows()).toHaveLength(1);
  });

  it('reloads the list from Try again after a failure', () => {
    http.expectOne(isList).flush({}, { status: 500, statusText: 'x' });
    fixture.detectChanges();
    const retry = Array.from(root.querySelectorAll('button')).find((b) => b.textContent?.includes('Try again')) as HTMLButtonElement;
    retry.click();
    flushList();
    expect(rows()).toHaveLength(2);
  });

  it('posts nothing and marks the amount touched when an empty form is submitted', () => {
    flushList();
    select(0);
    (root.querySelector('form.pay') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    http.expectNone('/api/v1/loans/LN-000002/repayments');
    expect(root.querySelector('mat-error')?.textContent).toContain('Enter an amount');
  });

  it('shows a generic message when posting fails without an API error', () => {
    flushList();
    select(0);
    type('50');
    vi.spyOn(TestBed.inject(LoansApiService), 'postRepayment').mockReturnValue(throwError(() => new Error('boom')));
    post().click();
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('The repayment could not be posted. Try again.');
  });

  it('keeps the selected loan when the list is reloaded and it is still there', () => {
    flushList();
    select(0);
    fixture.componentInstance.reload();
    flushList();
    expect(root.textContent).toContain('Repayment for LN-000002');
  });
});
