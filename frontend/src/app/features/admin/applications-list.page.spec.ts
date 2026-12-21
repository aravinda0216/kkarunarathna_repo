import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { MatSnackBar } from '@angular/material/snack-bar';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of } from 'rxjs';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { ApplicationSummary } from '../../core/models/application.models';
import type { ApplicationState } from '../../core/models/enums';
import { ApplicationsListPage } from './applications-list.page';
import { routes } from './applications.routes';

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

function app(id: string, state: ApplicationState, product = 'PERSONAL'): ApplicationSummary {
  return { ...REJECTED_APP, id, state, product_code: product, product_name: product === 'PERSONAL' ? 'Personal Loan' : 'Vehicle Loan' };
}

const ALL = [app('APP-000005', 'AUTO_REJECTED'), app('APP-000006', 'AUTO_APPROVED'), app('APP-000007', 'AUTO_REJECTED', 'VEHICLE')];
const CATALOGUE = { policy_version: 1, products: [{ product_code: 'PERSONAL', product_name: 'Personal Loan' }, { product_code: 'VEHICLE', product_name: 'Vehicle Loan' }] };

describe('ApplicationsListPage', () => {
  let http: HttpTestingController;
  let harness: RouterTestingHarness;
  let root: HTMLElement;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
        provideRouter([{ path: 'admin', component: ApplicationsListPage }]),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
  });

  afterEach(() => http.verify());

  const listRequests = () => http.match((r) => r.url === '/api/v1/admin/applications');

  async function open(url = '/admin', items: ApplicationSummary[] = ALL): Promise<void> {
    await harness.navigateByUrl(url);
    root = harness.routeNativeElement as HTMLElement;
    http.expectOne('/api/v1/catalogue').flush(CATALOGUE);
    flushList(items);
  }

  function flushList(items: ApplicationSummary[]): void {
    const [request] = listRequests();
    request?.flush({ items, total: items.length, limit: 50, offset: 0 });
    harness.detectChanges();
  }

  const rows = (): HTMLTableRowElement[] => Array.from(root.querySelectorAll('tbody tr'));

  async function choose(id: string, value: string): Promise<void> {
    const select = root.querySelector(`#${id}`) as HTMLSelectElement;
    select.value = value;
    select.dispatchEvent(new Event('change'));
    harness.detectChanges();
    await harness.fixture.whenStable();
  }

  it('is the default route of the applications feature', () => {
    expect(routes[0]?.component).toBe(ApplicationsListPage);
  });

  it('lists every application with its state, product and amount in rupees (AC1)', async () => {
    await open();
    expect(rows()).toHaveLength(3);
    const text = rows()[0]?.textContent ?? '';
    expect(text).toContain('APP-000005');
    expect(text).toContain('Asha Verma');
    expect(text).toContain('Personal Loan');
    expect(text).toContain('₹2,00,000.00');
    expect(text).toContain('Auto rejected');
    expect(text).toContain('v1');
  });

  it('offers a status option per application state and a product option per catalogue product', async () => {
    await open();
    const status = Array.from(root.querySelectorAll('#status option')).map((o) => (o as HTMLOptionElement).value);
    expect(status).toHaveLength(14);
    expect(status).toContain('AUTO_REJECTED');
    const product = Array.from(root.querySelectorAll('#product option')).map((o) => (o as HTMLOptionElement).value);
    expect(product).toEqual(['', 'PERSONAL', 'VEHICLE']);
  });

  it('updates the URL and the table when the status filter changes (AC1)', async () => {
    await open();
    await choose('status', 'AUTO_REJECTED');
    expect(TestBed.inject(Router).url).toBe('/admin?status=AUTO_REJECTED');
    const [request] = listRequests();
    expect(request?.request.params.getAll('status')).toEqual(['AUTO_REJECTED']);
    request?.flush({ items: [ALL[0], ALL[2]], total: 2, limit: 50, offset: 0 });
    harness.detectChanges();
    expect(rows()).toHaveLength(2);
  });

  it('combines status and product in the URL and the request', async () => {
    await open();
    await choose('status', 'AUTO_REJECTED');
    flushList([ALL[0] as ApplicationSummary, ALL[2] as ApplicationSummary]);
    await choose('product', 'VEHICLE');
    expect(TestBed.inject(Router).url).toBe('/admin?status=AUTO_REJECTED&product=VEHICLE');
    const [request] = listRequests();
    expect(request?.request.params.get('product')).toBe('VEHICLE');
    request?.flush({ items: [ALL[2]], total: 1, limit: 50, offset: 0 });
    harness.detectChanges();
    expect(rows()).toHaveLength(1);
  });

  it('restores the filters from the query parameters on load', async () => {
    await open('/admin?status=AUTO_REJECTED&product=VEHICLE', [ALL[2] as ApplicationSummary]);
    expect((root.querySelector('#status') as HTMLSelectElement).value).toBe('AUTO_REJECTED');
    expect((root.querySelector('#product') as HTMLSelectElement).value).toBe('VEHICLE');
    expect(rows()).toHaveLength(1);
  });

  it('ignores an unknown status in the URL', async () => {
    await open('/admin?status=BOGUS');
    expect((root.querySelector('#status') as HTMLSelectElement).value).toBe('');
  });

  it('clears the filters and the query parameters', async () => {
    await open('/admin?status=AUTO_REJECTED', [ALL[0] as ApplicationSummary]);
    (root.querySelector('button.clear') as HTMLButtonElement).click();
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/admin');
    flushList(ALL);
    expect(rows()).toHaveLength(3);
  });

  it('shows an empty state when no application matches', async () => {
    await open('/admin?status=CLOSED', []);
    expect(root.querySelector('table')).toBeNull();
    expect(root.querySelector('h2')?.textContent).toContain('No applications match these filters');
  });

  it('shows an alert when the list cannot be loaded', async () => {
    await harness.navigateByUrl('/admin');
    root = harness.routeNativeElement as HTMLElement;
    http.expectOne('/api/v1/catalogue').flush(CATALOGUE);
    listRequests()[0]?.flush({}, { status: 500, statusText: 'Server Error' });
    harness.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
  });

  it('shows Override only on AUTO_REJECTED rows (AC2)', async () => {
    await open();
    const hasOverride = rows().map((row) => row.querySelector('button')?.textContent?.includes('Override') ?? false);
    expect(hasOverride).toEqual([true, false, true]);
    expect(rows()[0]?.querySelector('button')?.getAttribute('aria-label')).toBe('Override APP-000005');
  });

  it('on a confirmed override marks the row Overridden and shows a snackbar (AC4)', async () => {
    await open();
    const result = { id: 'APP-000005', state: 'OVERRIDDEN', override: {} };
    const dialog = vi.spyOn(TestBed.inject(MatDialog), 'open').mockReturnValue({ afterClosed: () => of(result) } as never);
    const snack = vi.spyOn(TestBed.inject(MatSnackBar), 'open');
    (rows()[0]?.querySelector('button') as HTMLButtonElement).click();
    harness.detectChanges();
    expect(dialog).toHaveBeenCalled();
    expect(rows()[0]?.textContent).toContain('Overridden');
    expect(rows()[0]?.querySelector('button')).toBeNull();
    expect(snack.mock.calls[0]?.[0]).toContain('APP-000005');
  });

  it('leaves the row alone when the dialog is cancelled', async () => {
    await open();
    vi.spyOn(TestBed.inject(MatDialog), 'open').mockReturnValue({ afterClosed: () => of(undefined) } as never);
    (rows()[0]?.querySelector('button') as HTMLButtonElement).click();
    harness.detectChanges();
    expect(rows()[0]?.textContent).toContain('Auto rejected');
  });

  it('falls back to an empty product filter when the catalogue cannot be loaded', async () => {
    await harness.navigateByUrl('/admin');
    root = harness.routeNativeElement as HTMLElement;
    http.expectOne('/api/v1/catalogue').flush({}, { status: 500, statusText: 'Server Error' });
    flushList(ALL);
    const product = Array.from(root.querySelectorAll('#product option')).map((o) => (o as HTMLOptionElement).value);
    expect(product).toEqual(['']);
  });

  it('retries the list when Try again is pressed', async () => {
    await harness.navigateByUrl('/admin');
    root = harness.routeNativeElement as HTMLElement;
    http.expectOne('/api/v1/catalogue').flush(CATALOGUE);
    listRequests()[0]?.flush({}, { status: 500, statusText: 'Server Error' });
    harness.detectChanges();
    (root.querySelector('button.retry') as HTMLButtonElement).click();
    flushList(ALL);
    expect(rows()).toHaveLength(3);
  });

  it('requests the next page from the pager when there are more rows than one page', async () => {
    await harness.navigateByUrl('/admin');
    root = harness.routeNativeElement as HTMLElement;
    http.expectOne('/api/v1/catalogue').flush(CATALOGUE);
    listRequests()[0]?.flush({ items: ALL, total: 120, limit: 50, offset: 0 });
    harness.detectChanges();
    const next = Array.from(root.querySelectorAll<HTMLButtonElement>('tl-pager button')).find((b) => /next/i.test(b.textContent + (b.getAttribute('aria-label') ?? '')));
    expect(next).toBeDefined();
    next?.click();
    expect(listRequests()[0]?.request.params.get('offset')).toBe('50');
    listRequests()[0]?.flush({ items: [], total: 120, limit: 50, offset: 50 });
  });

  it('does not navigate when the filter form is submitted', async () => {
    await open();
    const form = root.querySelector('form.filters') as HTMLFormElement;
    const event = new Event('submit', { cancelable: true });
    form.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
  });
});
