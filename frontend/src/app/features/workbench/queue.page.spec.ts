import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { ApplicationSummary } from '../../core/models/application.models';
import { QueuePage } from './queue.page';

function summary(id: string, overrides: Partial<ApplicationSummary> = {}): ApplicationSummary {
  return {
    id,
    applicant_id: 'u-applicant-1',
    applicant_name: 'Asha Verma',
    product_code: 'PERSONAL',
    product_name: 'Personal Loan',
    amount: '1250000.00',
    tenure_months: 36,
    state: 'MANUAL_REVIEW',
    policy_version: 1,
    latest_outcome: 'MANUAL_REVIEW',
    score: 640,
    document_counts: { pending: 0, uploaded: 1, verified: 2, rejected: 0, total: 3 },
    submitted_at: '2026-12-10T09:00:00Z',
    updated_at: '2026-12-10T09:00:00Z',
    ...overrides,
  };
}

describe('QueuePage', () => {
  let http: HttpTestingController;
  let harness: RouterTestingHarness;
  let root: HTMLElement;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
        provideRouter([{ path: 'workbench', component: QueuePage }]),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
  });

  afterEach(() => http.verify());

  async function open(items: ApplicationSummary[]): Promise<void> {
    await harness.navigateByUrl('/workbench', QueuePage);
    http.expectOne((r) => r.url === '/api/v1/underwriting/queue').flush({ items, total: items.length, limit: 50, offset: 0 });
    harness.detectChanges();
    root = harness.routeNativeElement as HTMLElement;
  }

  it('lists each application in the order the API returns (oldest first) with its columns', async () => {
    await open([
      summary('APP-000011', { score: 640 }),
      summary('APP-000012', { applicant_name: 'Rohan Mehta', state: 'DOCS_VERIFIED', score: null, amount: '90000.00',
        document_counts: { pending: 0, uploaded: 0, verified: 2, rejected: 0, total: 2 } }),
    ]);
    const rows = Array.from(root.querySelectorAll('tbody tr'));
    expect(rows.map((r) => r.querySelector('a')?.textContent?.trim())).toEqual(['APP-000011', 'APP-000012']);
    const first = rows[0]?.textContent ?? '';
    expect(first).toContain('Asha Verma');
    expect(first).toContain('Personal Loan');
    expect(first).toContain('₹12,50,000.00');
    expect(first).toContain('Manual review');
    expect(first).toContain('640');
    expect(first).toContain('2 / 3');
    const second = rows[1]?.textContent ?? '';
    expect(second).toContain('Documents verified');
    expect(second).toContain('2 / 2');
  });

  it('shows a dash when an application has no score', async () => {
    await open([summary('APP-000012', { score: null })]);
    expect(root.querySelector('td.score')?.textContent?.trim()).toBe('-');
  });

  it('links the application id to its review page', async () => {
    await open([summary('APP-000011')]);
    expect(root.querySelector('tbody a')?.getAttribute('href')).toBe('/workbench/APP-000011');
  });

  it('pages through a queue longer than one page', async () => {
    const items = [summary('APP-000011')];
    await harness.navigateByUrl('/workbench', QueuePage);
    http.expectOne((r) => r.url === '/api/v1/underwriting/queue' && r.params.get('offset') === '0')
      .flush({ items, total: 120, limit: 50, offset: 0 });
    harness.detectChanges();
    root = harness.routeNativeElement as HTMLElement;
    expect(root.textContent).toContain('1–50 of 120');
    (root.querySelector('button[aria-label="Next page"]') as HTMLButtonElement).click();
    const next = http.expectOne((r) => r.url === '/api/v1/underwriting/queue' && r.params.get('offset') === '50');
    expect(next.request.params.get('limit')).toBe('50');
    next.flush({ items: [summary('APP-000099')], total: 120, limit: 50, offset: 50 });
    harness.detectChanges();
    expect(root.querySelector('tbody a')?.textContent?.trim()).toBe('APP-000099');
  });

  it('shows an empty state when nothing is waiting', async () => {
    await open([]);
    expect(root.textContent).toContain('No applications are waiting for review.');
    expect(root.querySelector('table')).toBeNull();
  });

  it('shows an error with a retry when the queue cannot be loaded', async () => {
    await harness.navigateByUrl('/workbench', QueuePage);
    http.expectOne((r) => r.url === '/api/v1/underwriting/queue').flush(
      { code: 'INTERNAL_ERROR', message: 'boom' },
      { status: 500, statusText: 'Server Error' },
    );
    harness.detectChanges();
    root = harness.routeNativeElement as HTMLElement;
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
    (root.querySelector('button.retry') as HTMLButtonElement).click();
    http.expectOne((r) => r.url === '/api/v1/underwriting/queue').flush({ items: [], total: 0, limit: 50, offset: 0 });
  });
});
