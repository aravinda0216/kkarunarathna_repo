import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { errorInterceptor } from '../../../core/http/error.interceptor';
import type { LoanSummary } from '../../../core/models/loan.models';
import {
  CLOSED_LOAN_ID,
  INSTALMENTS,
  LOAN_ID,
  loanSummary,
  repaymentResult,
  scheduleOf,
} from './repay.fixtures';
import { routes } from './repay.routes';

const SECOND = loanSummary({ id: 'LN-000001', product_name: 'Personal Loan', bucket: 'CURRENT', dpd: 0, total_overdue: '0.00' });

describe('Repay screen', () => {
  let http: HttpTestingController;
  let harness: RouterTestingHarness;
  let root: HTMLElement;

  async function settle(): Promise<void> {
    harness.detectChanges();
    await harness.fixture.whenStable();
    harness.detectChanges();
  }

  async function open(loans: LoanSummary[]): Promise<void> {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'repay', children: routes }]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/repay');
    root = harness.routeNativeElement as HTMLElement;
    http.expectOne((r) => r.url === '/api/v1/loans' && r.method === 'GET').flush({
      items: loans,
      total: loans.length,
      limit: 100,
      offset: 0,
    });
    await settle();
    if (loans[0] !== undefined) {
      http.expectOne(`/api/v1/loans/${loans[0].id}/schedule`).flush(scheduleOf(loans[0].id));
      await settle();
    }
  }

  function pay(text: string): void {
    const input = root.querySelector<HTMLInputElement>('input');
    if (input === null) {
      throw new Error('amount input missing');
    }
    input.value = text;
    input.dispatchEvent(new Event('input'));
    root.querySelector<HTMLButtonElement>('button[type="submit"]')?.click();
  }

  afterEach(() => http.verify());

  it('requests only ACTIVE and CLOSED loans of the signed-in applicant (F194)', async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'repay', children: routes }]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/repay');
    const request = http.expectOne((r) => r.url === '/api/v1/loans');
    expect(request.request.params.getAll('status')).toEqual(['ACTIVE', 'CLOSED']);
    request.flush({ items: [], total: 0, limit: 100, offset: 0 });
    await settle();
    root = harness.routeNativeElement as HTMLElement;
    expect(root.textContent).toContain('You have no loans to repay yet');
  });

  it('shows each loan and opens the first one with its summary (F194)', async () => {
    await open([loanSummary(), SECOND]);
    expect(root.querySelectorAll('.loan-button')).toHaveLength(2);
    expect(root.querySelector('.loan-button')?.getAttribute('aria-current')).toBe('true');
    expect(root.querySelector('tl-loan-summary-card')?.textContent).toContain('DPD-30');
  });

  it('lists every instalment of the selected loan (F195)', async () => {
    await open([loanSummary()]);
    expect(root.querySelectorAll('tbody tr')).toHaveLength(INSTALMENTS.length);
  });

  it('switches loan and loads that loan\'s schedule', async () => {
    await open([loanSummary(), SECOND]);
    root.querySelectorAll<HTMLButtonElement>('.loan-button')[1]?.click();
    await settle();
    http.expectOne('/api/v1/loans/LN-000001/schedule').flush(scheduleOf('LN-000001', INSTALMENTS.slice(0, 2)));
    await settle();
    expect(root.querySelectorAll('tbody tr')).toHaveLength(2);
    expect(root.querySelector('tl-loan-summary-card')?.textContent).toContain('Personal Loan');
  });

  it.each([
    ['', 'Enter an amount'],
    ['0', 'Amount must be greater than 0'],
    ['-5', 'Amount must be greater than 0'],
    ['10.123', 'Use at most 2 decimal places'],
  ])('shows an inline error for %j and posts nothing (F196)', async (text, message) => {
    await open([loanSummary()]);
    pay(text);
    await settle();
    expect(root.querySelector('mat-error')?.textContent).toContain(message);
  });

  it('posts a valid amount, shows the allocation and refreshes outstanding principal and bucket (F196)', async () => {
    await open([loanSummary()]);
    pay('137500');
    const request = http.expectOne(`/api/v1/loans/${LOAN_ID}/repayments`);
    expect(request.request.body).toEqual({ amount: '137500.00' });
    request.flush(repaymentResult(), { status: 201, statusText: 'Created' });
    await settle();
    http.expectOne(`/api/v1/loans/${LOAN_ID}/schedule`).flush(scheduleOf());
    await settle();

    const allocation = root.querySelector('.allocation')?.textContent ?? '';
    expect(allocation).toContain('₹1,37,500.00');
    expect(allocation).toContain('₹2,000.00');
    expect(allocation).toContain('₹1,33,600.00');
    expect(allocation).toContain('₹1,900.00');
    const card = root.querySelector('tl-loan-summary-card')?.textContent ?? '';
    expect(card).toContain('₹1,89,500.00');
    expect(card).toContain('Current');
    expect(card).not.toContain('DPD-30');
    expect(root.querySelector<HTMLInputElement>('input')?.value).toBe('');
  });

  it('shows the server message when the payment is refused (F196)', async () => {
    await open([loanSummary()]);
    pay('999999999.00');
    http.expectOne(`/api/v1/loans/${LOAN_ID}/repayments`).flush(
      { code: 'VALIDATION_FAILED', message: 'Amount exceeds the payoff amount.', details: {} },
      { status: 400, statusText: 'Bad Request' },
    );
    await settle();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Amount exceeds the payoff amount.');
    expect(root.querySelector('.allocation')).toBeNull();
  });

  it('offers no payment form for a closed loan', async () => {
    await open([loanSummary({ id: CLOSED_LOAN_ID, state: 'CLOSED', outstanding_principal: '0.00' })]);
    expect(root.querySelector('form')).toBeNull();
    expect(root.textContent).toContain('This loan is fully repaid');
  });

  it('offers a retry when the loans cannot be loaded', async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'repay', children: routes }]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/repay');
    http.expectOne('/api/v1/loans?status=ACTIVE&status=CLOSED&limit=100').flush(null, { status: 500, statusText: 'Server Error' });
    await settle();
    root = harness.routeNativeElement as HTMLElement;
    expect(root.textContent).toContain('Could not load your loans');
    expect(root.querySelector('.retry')).not.toBeNull();
  });

  it('retries loading the loans from the Retry button', async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'repay', children: routes }]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/repay');
    const url = '/api/v1/loans?status=ACTIVE&status=CLOSED&limit=100';
    http.expectOne(url).flush(null, { status: 500, statusText: 'Server Error' });
    await settle();
    root = harness.routeNativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.retry')?.click();
    await settle();
    http.expectOne(url).flush({ items: [], total: 0, limit: 100, offset: 0 });
    await settle();
    expect(root.textContent).not.toContain('Could not load your loans');
  });

  it('shows an alert when the schedule of the selected loan cannot be loaded', async () => {
    await open([loanSummary(), SECOND]);
    root.querySelectorAll<HTMLButtonElement>('.loan-button')[1]?.click();
    await settle();
    http.expectOne('/api/v1/loans/LN-000001/schedule').flush(null, { status: 500, statusText: 'Server Error' });
    await settle();
    expect(root.textContent).toContain('Could not load the schedule');
  });

  it('sends a second payment submit only once while the first is in flight', async () => {
    await open([loanSummary()]);
    pay('1000');
    pay('1000');
    const requests = http.match(`/api/v1/loans/${LOAN_ID}/repayments`);
    expect(requests).toHaveLength(1);
    requests[0]?.flush(repaymentResult(), { status: 201, statusText: 'Created' });
    await settle();
    http.expectOne(`/api/v1/loans/${LOAN_ID}/schedule`).flush(scheduleOf());
  });
});
