import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { MatSnackBar } from '@angular/material/snack-bar';
import { of } from 'rxjs';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { LoanSummary } from '../../core/models/loan.models';
import { DisbursementsPage } from './disbursements.page';
import { routes } from './disbursements.routes';

function loan(id: string, name: string, amount: string): LoanSummary {
  return {
    id,
    application_id: 'APP-000015',
    applicant_id: 'u-applicant-1',
    applicant_name: name,
    product_code: 'PERSONAL',
    product_name: 'Personal Loan',
    approved_amount: amount,
    annual_rate: '13.50',
    tenure_months: 24,
    emi: '11957.00',
    outstanding_principal: amount,
    outstanding_interest: '0.00',
    dpd: 0,
    bucket: 'CURRENT',
    state: 'APPROVED',
    approved_on: '2026-12-12',
    disbursed_on: null,
    next_due_date: null,
    total_overdue: '0.00',
  };
}

const PENDING = [loan('LN-000006', 'Asha Verma', '250000.00'), loan('LN-000009', 'Rohan Mehta', '1500000.00')];

describe('DisbursementsPage', () => {
  let fixture: ComponentFixture<DisbursementsPage>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(DisbursementsPage);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function flushList(items: LoanSummary[] = PENDING): void {
    http.expectOne((r) => r.url === '/api/v1/disbursements/pending').flush({ items, total: items.length, limit: 50, offset: 0 });
    fixture.detectChanges();
  }

  const rows = (): HTMLTableRowElement[] => Array.from(root.querySelectorAll('tbody tr'));

  it('is the default route of the disbursements feature', () => {
    expect(routes[0]?.component).toBe(DisbursementsPage);
    flushList();
  });

  it('shows a loading status first, then one row per APPROVED loan in rupees (AC1)', () => {
    const loading = root.querySelector('.loading');
    expect(loading?.getAttribute('role')).toBe('status');
    expect(loading?.textContent).toContain('Loading');
    flushList();
    expect(root.querySelector('h1')?.textContent).toContain('Disbursements');
    expect(rows()).toHaveLength(2);
    const first = rows()[0]?.textContent ?? '';
    expect(first).toContain('LN-000006');
    expect(first).toContain('Asha Verma');
    expect(first).toContain('Personal Loan');
    expect(first).toContain('₹2,50,000.00');
    expect(first).toContain('12 Dec 2026');
    expect(rows()[1]?.textContent).toContain('₹15,00,000.00');
  });

  it('shows an empty state when nothing awaits disbursement', () => {
    flushList([]);
    expect(root.querySelector('table')).toBeNull();
    expect(root.querySelector('h2')?.textContent).toContain('No loans are waiting for disbursement');
  });

  it('shows an alert when the list cannot be loaded, with a retry', () => {
    http.expectOne((r) => r.url === '/api/v1/disbursements/pending').flush({}, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
    (root.querySelector('button.retry') as HTMLButtonElement).click();
    flushList();
    expect(rows()).toHaveLength(2);
  });

  it('opens the dialog from a named Disburse button; on success it snackbars the reference and removes the row (AC2, AC3)', () => {
    flushList();
    const result = { disbursement: { reference: 'NEFT-STUB-000007' } };
    const open = vi.spyOn(TestBed.inject(MatDialog), 'open').mockReturnValue({ afterClosed: () => of({ kind: 'done', result }) } as never);
    const snack = vi.spyOn(TestBed.inject(MatSnackBar), 'open');
    const button = rows()[0]?.querySelector('button') as HTMLButtonElement;
    expect(button.textContent).toContain('Disburse');
    expect(button.getAttribute('aria-label')).toBe('Disburse loan LN-000006');
    button.click();
    fixture.detectChanges();
    expect(open).toHaveBeenCalled();
    expect(snack.mock.calls[0]?.[0]).toContain('NEFT-STUB-000007');
    expect(snack.mock.calls[0]?.[0]).toContain('LN-000006');
    expect(rows()).toHaveLength(1);
    expect(rows()[0]?.textContent).toContain('LN-000009');
  });

  it('on a 409 conflict shows the message and refreshes the list', () => {
    flushList();
    vi.spyOn(TestBed.inject(MatDialog), 'open').mockReturnValue({
      afterClosed: () => of({ kind: 'conflict', message: 'Loan already disbursed' }),
    } as never);
    (rows()[0]?.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Loan already disbursed');
    flushList([PENDING[1] as LoanSummary]);
    expect(rows()).toHaveLength(1);
  });

  it('leaves the list unchanged when the dialog is cancelled', () => {
    flushList();
    vi.spyOn(TestBed.inject(MatDialog), 'open').mockReturnValue({ afterClosed: () => of(undefined) } as never);
    (rows()[0]?.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(rows()).toHaveLength(2);
  });

  it('treats the empty-string result of a bare mat-dialog-close (Cancel) as a cancel', () => {
    flushList();
    vi.spyOn(TestBed.inject(MatDialog), 'open').mockReturnValue({ afterClosed: () => of('') } as never);
    (rows()[0]?.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(rows()).toHaveLength(2);
  });
});
