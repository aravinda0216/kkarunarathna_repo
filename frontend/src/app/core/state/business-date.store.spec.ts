import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { BusinessDateStore } from './business-date.store';

const VIEW = {
  business_date: '2026-12-12',
  last_eod_business_date: '2026-12-12',
  last_eod_run_at: '2026-12-12T09:00:01Z',
};

describe('BusinessDateStore', () => {
  let store: BusinessDateStore;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    store = TestBed.inject(BusinessDateStore);
    http = TestBed.inject(HttpTestingController);
  });

  it('starts without a date', () => {
    expect(store.businessDate()).toBeNull();
    expect(store.loadFailed()).toBe(false);
  });

  it('loads the current business date', () => {
    store.load();
    http.expectOne('/api/v1/business-date').flush(VIEW);
    expect(store.businessDate()).toBe('2026-12-12');
    expect(store.loadFailed()).toBe(false);
  });

  it('records a failed load instead of hiding it', () => {
    store.load();
    http.expectOne('/api/v1/business-date').flush(null, { status: 500, statusText: 'err' });
    expect(store.businessDate()).toBeNull();
    expect(store.loadFailed()).toBe(true);
  });

  it('forgets the date on clear and clears an earlier failure on reload', () => {
    store.load();
    http.expectOne('/api/v1/business-date').flush(null, { status: 500, statusText: 'err' });
    store.load();
    http.expectOne('/api/v1/business-date').flush(VIEW);
    expect(store.loadFailed()).toBe(false);
    store.clear();
    expect(store.businessDate()).toBeNull();
  });
});
