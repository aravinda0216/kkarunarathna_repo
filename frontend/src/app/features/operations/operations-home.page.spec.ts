import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { errorInterceptor } from '../../core/http/error.interceptor';
import { OperationsHomePage } from './operations-home.page';
import { routes } from './operations-home.routes';

const VIEW = { business_date: '2026-12-12', last_eod_business_date: null, last_eod_run_at: null };
const EMPTY_PAGE = { items: [], total: 0, limit: 50, offset: 0 };

describe('OperationsHomePage', () => {
  let fixture: ComponentFixture<OperationsHomePage>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(OperationsHomePage);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
    http.expectOne('/api/v1/business-date').flush(VIEW);
    http.expectOne((r) => r.url === '/api/v1/loans').flush(EMPTY_PAGE);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  it('is the default route of the operations home feature', () => {
    expect(routes[0]?.component).toBe(OperationsHomePage);
  });

  it('shows one h1 and the three panels', () => {
    expect(root.querySelectorAll('h1')).toHaveLength(1);
    const headings = Array.from(root.querySelectorAll('h2')).map((h) => h.textContent?.trim());
    expect(headings).toEqual(['Business date', 'End of day', 'Post a repayment']);
  });

  it('after an end-of-day run it refreshes the last-run dates and the loan list', () => {
    const run = Array.from(root.querySelectorAll('button')).find((b) => b.textContent?.includes('Run end-of-day')) as HTMLButtonElement;
    run.click();
    http.expectOne('/api/v1/operations/eod').flush({
      business_date: '2026-12-12',
      loans_processed: 0,
      bucket_changes: 0,
      changes: [],
      counts_by_bucket: { CURRENT: 0, DPD_30: 0, DPD_60: 0, DPD_90: 0, NPA: 0 },
      last_eod_run_at: '2026-12-12T09:00:00Z',
    });
    http.expectOne('/api/v1/business-date').flush({ ...VIEW, last_eod_business_date: '2026-12-12', last_eod_run_at: '2026-12-12T09:00:00Z' });
    http.expectOne((r) => r.url === '/api/v1/loans').flush(EMPTY_PAGE);
    fixture.detectChanges();
    expect(root.textContent).toContain('12 Dec 2026, 09:00 UTC');
  });
});
