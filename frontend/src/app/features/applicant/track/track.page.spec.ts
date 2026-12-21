import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { errorInterceptor } from '../../../core/http/error.interceptor';
import type { ApplicationDetail, ApplicationSummary } from '../../../core/models/application.models';
import { detail, doc, must } from '../apply/apply.fixtures';
import { routes } from './track.routes';

const REASON = 'Rent agreement expired. Please upload a current utility bill.';

function summary(application: ApplicationDetail): ApplicationSummary {
  return {
    id: application.id,
    applicant_id: application.applicant_id,
    applicant_name: application.applicant_name,
    product_code: application.product_code,
    product_name: application.product_name,
    amount: application.amount,
    tenure_months: application.tenure_months,
    state: application.state,
    policy_version: application.policy_version,
    latest_outcome: application.latest_outcome,
    score: null,
    document_counts: application.document_counts,
    submitted_at: application.submitted_at,
    updated_at: application.updated_at,
  };
}

const PENDING_APP = detail({
  id: 'APP-000009',
  product_name: 'Vehicle Loan',
  amount: '900000.00',
  documents: [
    doc('DOC-1', 'ID proof', 'VERIFIED'),
    doc('DOC-2', 'Address proof', 'REJECTED', REASON),
  ],
});
const REJECTED_APP = detail({
  id: 'APP-000011',
  product_name: 'Personal Loan',
  amount: '500000.00',
  state: 'AUTO_REJECTED',
  latest_outcome: 'AUTO_REJECT',
  submitted_at: '2026-12-05T18:20:00Z',
  documents: [],
  decision: {
    ...detail().decision,
    outcome: 'AUTO_REJECT',
    reason_codes: [
      {
        code: 'R-SCR-01',
        customer_message: 'We are unable to offer this loan based on our credit assessment.',
        internal_description: 'INTERNAL: score 412 below auto-reject cut-off 500',
      },
    ],
    customer_messages: ['We are unable to offer this loan based on our credit assessment.'],
  },
  timeline: [
    { from_state: null, to_state: 'SUBMITTED', business_date: '2026-12-05', changed_at: '2026-12-05T18:20:00Z' },
    { from_state: 'SUBMITTED', to_state: 'AUTO_REJECTED', business_date: '2026-12-05', changed_at: '2026-12-05T18:20:01Z' },
  ],
});

describe('Track screen', () => {
  let http: HttpTestingController;
  let harness: RouterTestingHarness;
  let root: HTMLElement;

  async function open(url = '/track'): Promise<void> {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'track', children: routes }]),
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(url);
    root = must(harness.routeNativeElement as HTMLElement | null);
  }

  function flushList(items: ApplicationSummary[]): void {
    http.expectOne((r) => r.url === '/api/v1/applications' && r.method === 'GET').flush({
      items,
      total: items.length,
      limit: 100,
      offset: 0,
    });
  }

  async function settle(): Promise<void> {
    harness.detectChanges();
    await harness.fixture.whenStable();
    harness.detectChanges();
  }

  async function openWithApps(): Promise<void> {
    await open();
    flushList([summary(PENDING_APP), summary(REJECTED_APP)]);
    await settle();
    http.expectOne('/api/v1/applications/APP-000009').flush(PENDING_APP);
    await settle();
  }

  afterEach(() => http.verify());

  it('lists applications with product, amount, state and submission date, and opens the newest (F139)', async () => {
    await openWithApps();
    const buttons = root.querySelectorAll('.app-button');
    expect(buttons).toHaveLength(2);
    const first = buttons[0]?.textContent ?? '';
    expect(first).toContain('Vehicle Loan');
    expect(first).toContain('₹9,00,000.00');
    expect(first).toContain('Documents pending');
    expect(first).toContain('7 Dec 2026');
    expect(buttons[0]?.getAttribute('aria-current')).toBe('true');
    expect(TestBed.inject(Router).url).toBe('/track/APP-000009');
  });

  it('shows the status timeline of the selected application (F139)', async () => {
    await openWithApps();
    const labels = Array.from(root.querySelectorAll('.timeline .label')).map((l) => l.textContent?.trim());
    expect(labels.slice(0, 3)).toEqual(['Submitted', 'Scored', 'Documents pending']);
    expect(root.querySelector('.timeline [aria-current="step"]')?.textContent).toContain('Documents pending');
  });

  it('selecting another application shows its own timeline and decision (F139, F140)', async () => {
    await openWithApps();
    must(root.querySelectorAll<HTMLButtonElement>('.app-button')[1]).click();
    await settle();
    http.expectOne('/api/v1/applications/APP-000011').flush(REJECTED_APP);
    await settle();
    expect(TestBed.inject(Router).url).toBe('/track/APP-000011');
    const labels = Array.from(root.querySelectorAll('.timeline .label')).map((l) => l.textContent?.trim());
    expect(labels).toEqual(['Submitted', 'Auto rejected']);
    expect(root.textContent).toContain('No documents are needed for this application.');
  });

  it('shows customer messages and never internal descriptions (F140)', async () => {
    await open('/track/APP-000011');
    flushList([summary(REJECTED_APP)]);
    await settle();
    http.expectOne('/api/v1/applications/APP-000011').flush(REJECTED_APP);
    await settle();
    const text = root.textContent ?? '';
    expect(text).toContain('We are unable to offer this loan based on our credit assessment.');
    expect(text).not.toContain('INTERNAL');
    expect(text).not.toContain('R-SCR-01');
  });

  it('lists documents with status text and icon; REJECTED rows show the reason and Re-upload (F141)', async () => {
    await openWithApps();
    const rows = Array.from(root.querySelectorAll('li.doc'));
    expect(rows.map((r) => r.querySelector('.chip-text')?.textContent)).toEqual(['Verified', 'Rejected']);
    expect(rows.every((r) => r.querySelector('mat-icon') !== null)).toBe(true);
    expect(rows[1]?.textContent).toContain(REASON);
    const buttons = root.querySelectorAll('li.doc button');
    expect(buttons).toHaveLength(1);
    expect(buttons[0]?.textContent?.trim()).toBe('Re-upload');
    expect(root.textContent).toContain('Action needed');
  });

  it('re-uploading the last rejected document leaves DOCS_PENDING (F142)', async () => {
    await openWithApps();
    const picker = must(root.querySelector<HTMLInputElement>('input[aria-label="Choose file for Address proof"]'));
    Object.defineProperty(picker, 'files', { value: { item: () => new File(['%PDF'], 'bill.pdf') } });
    picker.dispatchEvent(new Event('change'));
    await settle();
    const upload = http.expectOne('/api/v1/applications/APP-000009/documents/DOC-2/upload');
    upload.flush({ ...doc('DOC-2', 'Address proof', 'UPLOADED'), application_state: 'AUTO_APPROVED' });
    await settle();
    const refreshed = detail({
      id: 'APP-000009',
      product_name: 'Vehicle Loan',
      amount: '900000.00',
      state: 'AUTO_APPROVED',
      documents: [doc('DOC-1', 'ID proof', 'VERIFIED'), doc('DOC-2', 'Address proof', 'UPLOADED')],
    });
    http.expectOne('/api/v1/applications/APP-000009').flush(refreshed);
    await settle();
    const rows = Array.from(root.querySelectorAll('li.doc'));
    expect(rows[1]?.querySelector('.chip-text')?.textContent).toBe('Uploaded');
    expect(root.querySelector('.detail tl-status-chip .chip-text')?.textContent).toBe('Auto approved');
    expect(root.querySelector('.detail tl-status-chip')?.textContent).not.toContain('Documents pending');
    expect(root.querySelector('.app-button tl-status-chip .chip-text')?.textContent).toBe('Auto approved');
    expect(root.textContent).toContain('Your application is back with our verification team.');
    expect(root.textContent).not.toContain('Action needed');
  });

  it('shows an alert when the re-upload fails and keeps the row rejected', async () => {
    await openWithApps();
    const picker = must(root.querySelector<HTMLInputElement>('input[aria-label="Choose file for Address proof"]'));
    Object.defineProperty(picker, 'files', { value: { item: () => new File(['x'], 'bill.exe') } });
    picker.dispatchEvent(new Event('change'));
    await settle();
    http.expectOne('/api/v1/applications/APP-000009/documents/DOC-2/upload').flush(
      { code: 'VALIDATION_ERROR', message: 'Unsupported file type', details: {} },
      { status: 422, statusText: 'Unprocessable' },
    );
    await settle();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Unsupported file type');
    expect(root.querySelectorAll('li.doc .chip-text')[1]?.textContent).toBe('Rejected');
  });

  it('shows an empty state with a link to Apply when there are no applications', async () => {
    await open();
    flushList([]);
    await settle();
    expect(root.textContent).toContain('You have no applications yet');
    expect(root.querySelector('a[href="/apply"]')).not.toBeNull();
  });

  it('shows an error with retry when the list fails to load', async () => {
    await open();
    http.expectOne('/api/v1/applications?limit=100').flush(
      { code: 'INTERNAL_ERROR', message: 'boom', details: {} },
      { status: 500, statusText: 'Server Error' },
    );
    await settle();
    expect(root.querySelector('[role="alert"]')).not.toBeNull();
    must(root.querySelector<HTMLButtonElement>('button.retry')).click();
    await settle();
    flushList([]);
    await settle();
    expect(root.textContent).toContain('You have no applications yet');
  });

  it('shows an error when an application cannot be opened', async () => {
    await open('/track/APP-404');
    flushList([summary(PENDING_APP)]);
    await settle();
    http.expectOne('/api/v1/applications/APP-404').flush(
      { code: 'NOT_FOUND', message: 'Application not found', details: {} },
      { status: 404, statusText: 'Not Found' },
    );
    await settle();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Application not found');
  });
});
