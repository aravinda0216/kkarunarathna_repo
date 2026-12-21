import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { errorInterceptor } from '../../../core/http/error.interceptor';
import { LOAN_ID, loanSummary, repaymentResult, scheduleOf } from './repay.fixtures';
import { RepayStore } from './repay.store';

const LIST = '/api/v1/loans?status=ACTIVE&status=CLOSED&limit=100';

describe('RepayStore', () => {
  let http: HttpTestingController;
  let store: RepayStore;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [RepayStore, provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    store = TestBed.inject(RepayStore);
  });

  afterEach(() => http.verify());

  it('posts nothing when no loan is selected', () => {
    store.pay({ amount: '10.00' });
    http.expectNone(() => true);
    expect(store.paying()).toBe(false);
  });

  it('posts nothing while a payment is already in flight', () => {
    store.loadLoans();
    http.expectOne(LIST).flush({ items: [loanSummary()], total: 1, limit: 100, offset: 0 });
    http.expectOne(`/api/v1/loans/${LOAN_ID}/schedule`).flush(scheduleOf());
    store.pay({ amount: '10.00' });
    store.pay({ amount: '10.00' });
    const requests = http.match(`/api/v1/loans/${LOAN_ID}/repayments`);
    expect(requests).toHaveLength(1);
    requests[0]?.flush(repaymentResult(), { status: 201, statusText: 'Created' });
    http.expectOne(`/api/v1/loans/${LOAN_ID}/schedule`).flush(scheduleOf());
  });

  it('discards the schedule answer and failure for a loan that is no longer selected', () => {
    store.select('LN-A');
    store.select('LN-B');
    http.expectOne('/api/v1/loans/LN-A/schedule').flush({}, { status: 500, statusText: 'Server Error' });
    expect(store.scheduleState()).toBe('loading');
    http.expectOne('/api/v1/loans/LN-B/schedule').flush(scheduleOf('LN-B'));
    expect(store.scheduleState()).toBe('ready');
  });

  it('marks the schedule failed when the selected loan fails to load', () => {
    store.select('LN-A');
    http.expectOne('/api/v1/loans/LN-A/schedule').flush({}, { status: 500, statusText: 'Server Error' });
    expect(store.scheduleState()).toBe('failed');
  });

  it('ignores a late schedule for a loan that is no longer selected', () => {
    store.select('LN-A');
    store.select('LN-B');
    http.expectOne('/api/v1/loans/LN-A/schedule').flush(scheduleOf('LN-A'));
    expect(store.schedule()).toBeNull();
    http.expectOne('/api/v1/loans/LN-B/schedule').flush(scheduleOf('LN-B'));
  });
});
