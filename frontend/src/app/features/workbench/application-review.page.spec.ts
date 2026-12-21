import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting, type TestRequest } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { MatSnackBar } from '@angular/material/snack-bar';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of } from 'rxjs';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { ApplicationDetail, DocumentView } from '../../core/models/application.models';
import type { ApplicationState, DocumentStatus } from '../../core/models/enums';
import { ApplicationReviewPage } from './application-review.page';

function doc(id: string, label: string, status: DocumentStatus): DocumentView {
  return {
    id, application_id: 'APP-000011', document_type: label.toUpperCase(), label, position: 1, status,
    filename: `${label}.pdf`, content_type: 'application/pdf', size_bytes: 2048,
    uploaded_at: '2026-12-11T10:00:00Z', rejection_reason: null, reviewed_by: null, reviewed_at: null,
  };
}

function detail(documents: DocumentView[], state: ApplicationState = 'MANUAL_REVIEW'): ApplicationDetail {
  return {
    id: 'APP-000011', applicant_id: 'u-applicant-1', applicant_name: 'Asha Verma', product_code: 'PERSONAL',
    product_name: 'Personal Loan', amount: '1250000.00', tenure_months: 36, state, policy_version: 3,
    latest_outcome: 'MANUAL_REVIEW', score: 640,
    document_counts: { pending: 0, uploaded: 0, verified: 0, rejected: 0, total: documents.length },
    submitted_at: '2026-12-10T09:00:00Z', updated_at: '2026-12-10T09:00:00Z', annual_rate: '0.1250',
    declared_monthly_income: '150000.00', date_of_birth: '1991-04-12', pan_masked: 'XXXXX0000X',
    aadhaar_masked: 'XXXX XXXX 0000', submitted_business_date: '2026-12-10',
    bureau_flags: { prior_default: false, recent_delinquency: true, high_existing_emi: false },
    decision: {
      id: 'dec-1', outcome: 'MANUAL_REVIEW', customer_messages: [], policy_version: 3, decided_by: 'system',
      decided_by_role: null, comment: null, decided_at: '2026-12-10T09:00:00Z', business_date: '2026-12-10',
      reason_codes: [{ code: 'M-DLQ-01', customer_message: 'Needs a manual check', internal_description: 'Recent delinquency in the bureau file' }],
    },
    decisions: [], documents, timeline: [], loan_id: null, override: null,
  };
}

const UPLOADED = doc('d1', 'PAN card', 'UPLOADED');
const VERIFIED = doc('d2', 'Salary slip', 'VERIFIED');
const REJECTED = doc('d3', 'Bank statement', 'REJECTED');

describe('ApplicationReviewPage', () => {
  let http: HttpTestingController;
  let harness: RouterTestingHarness;
  let root: HTMLElement;
  let dialogResult: unknown;
  const open = vi.fn();
  const snack = vi.fn();

  beforeEach(async () => {
    open.mockReset();
    snack.mockReset();
    dialogResult = undefined;
    open.mockImplementation(() => ({ afterClosed: () => of(dialogResult) }));
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
        provideRouter([
          { path: 'workbench', children: [] },
          { path: 'workbench/:id', component: ApplicationReviewPage },
        ]),
        { provide: MatDialog, useValue: { open } },
        { provide: MatSnackBar, useValue: { open: snack } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
  });

  afterEach(() => http.verify());

  async function show(body: ApplicationDetail): Promise<void> {
    await harness.navigateByUrl('/workbench/APP-000011', ApplicationReviewPage);
    http.expectOne('/api/v1/applications/APP-000011').flush(body);
    harness.detectChanges();
    root = harness.routeNativeElement as HTMLElement;
  }

  const action = (label: string): HTMLButtonElement =>
    Array.from(root.querySelectorAll<HTMLButtonElement>('.actions button')).find((b) => b.textContent?.trim() === label) as HTMLButtonElement;

  function reload(body: ApplicationDetail): void {
    http.expectOne('/api/v1/applications/APP-000011').flush(body);
    harness.detectChanges();
  }

  it('shows score, Yes/No bureau flags, reason codes with internal descriptions, policy version and masked ids', async () => {
    await show(detail([UPLOADED]));
    const text = root.textContent ?? '';
    expect(text).toContain('640');
    expect(text).toMatch(/Prior default\s*No/);
    expect(text).toMatch(/Recent delinquency\s*Yes/);
    expect(text).toMatch(/High existing EMI\s*No/);
    expect(text).toContain('M-DLQ-01');
    expect(text).toContain('Recent delinquency in the bureau file');
    expect(text).toContain('Policy v3');
    expect(text).toContain('XXXXX0000X');
    expect(text).toContain('XXXX XXXX 0000');
  });

  it('never renders a raw PAN or Aadhaar even if the API sent one', async () => {
    await show({ ...detail([UPLOADED]), pan_masked: 'ABCDE1234F', aadhaar_masked: '123456789012' });
    const text = root.textContent ?? '';
    expect(text).not.toContain('ABCDE1234F');
    expect(text).not.toContain('123456789012');
    expect(text).toContain('XXXXX1234X');
    expect(text).toContain('XXXX XXXX 9012');
  });

  it('shows bureau flags as unavailable when the API has none', async () => {
    await show({ ...detail([UPLOADED]), bureau_flags: null });
    expect(root.textContent).toContain('Bureau flags are not available');
  });

  it.each([
    ['an Uploaded document remains', [UPLOADED, VERIFIED], 'MANUAL_REVIEW' as ApplicationState, true],
    ['a document is Rejected', [REJECTED, VERIFIED], 'MANUAL_REVIEW' as ApplicationState, true],
    ['every document is Verified', [VERIFIED, doc('d9', 'Address proof', 'VERIFIED')], 'DOCS_VERIFIED' as ApplicationState, false],
  ])('Approve button state when %s', async (_name, documents, state, disabled) => {
    await show(detail(documents, state));
    expect(action('Approve').disabled).toBe(disabled);
  });

  it.each([
    ['no document is Rejected', [UPLOADED, VERIFIED], true],
    ['a document is Rejected', [REJECTED, VERIFIED], false],
  ])('Request re-upload button state when %s', async (_name, documents, disabled) => {
    await show(detail(documents));
    expect(action('Request re-upload').disabled).toBe(disabled);
  });

  it('verifies a document and refreshes the application', async () => {
    await show(detail([UPLOADED, VERIFIED]));
    (root.querySelector('button[aria-label="Verify PAN card"]') as HTMLButtonElement).click();
    const request: TestRequest = http.expectOne('/api/v1/applications/APP-000011/documents/d1/verify');
    expect(request.request.method).toBe('POST');
    request.flush({ ...UPLOADED, status: 'VERIFIED', application_state: 'DOCS_VERIFIED' });
    reload(detail([{ ...UPLOADED, status: 'VERIFIED' }, VERIFIED], 'DOCS_VERIFIED'));
    expect(action('Approve').disabled).toBe(false);
  });

  it('rejects a document with the reason from the dialog', async () => {
    dialogResult = 'Photo is blurred';
    await show(detail([UPLOADED]));
    (root.querySelector('button[aria-label="Reject PAN card"]') as HTMLButtonElement).click();
    const request = http.expectOne('/api/v1/applications/APP-000011/documents/d1/reject');
    expect(request.request.body).toEqual({ reason: 'Photo is blurred' });
    request.flush({ ...UPLOADED, status: 'REJECTED', application_state: 'MANUAL_REVIEW' });
    reload(detail([{ ...UPLOADED, status: 'REJECTED', rejection_reason: 'Photo is blurred' }]));
    expect(action('Request re-upload').disabled).toBe(false);
  });

  it.each([undefined, ''])('sends nothing when the reject dialog is cancelled (%j)', async (cancelled) => {
    dialogResult = cancelled;
    await show(detail([UPLOADED]));
    (root.querySelector('button[aria-label="Reject PAN card"]') as HTMLButtonElement).click();
    http.expectNone((r) => r.url.endsWith('/reject'));
    expect(root.querySelectorAll('tbody tr').length).toBe(1);
  });

  it('approves, tells the underwriter and shows the Approved state with every decision closed', async () => {
    await show(detail([VERIFIED], 'DOCS_VERIFIED'));
    action('Approve').click();
    http.expectOne('/api/v1/applications/APP-000011/approve').flush({ id: 'APP-000011', state: 'APPROVED', loan_id: 'LN-000004' });
    reload(detail([VERIFIED], 'APPROVED'));
    expect(snack).toHaveBeenCalledWith(expect.stringContaining('LN-000004'), 'Dismiss', expect.anything());
    expect(root.querySelector('tl-status-chip')?.textContent).toContain('Approved');
    for (const label of ['Approve', 'Request re-upload', 'Reject application']) {
      expect(action(label).disabled).toBe(true);
    }
    expect(root.textContent).toContain('No decision can be recorded while the application is Approved');
  });

  it('requests a re-upload and closes the decisions while the applicant replaces documents', async () => {
    await show(detail([REJECTED, VERIFIED]));
    action('Request re-upload').click();
    http.expectOne('/api/v1/applications/APP-000011/request-reupload').flush({ id: 'APP-000011', state: 'DOCS_PENDING', loan_id: null });
    reload(detail([REJECTED, VERIFIED], 'DOCS_PENDING'));
    expect(root.querySelector('tl-status-chip')?.textContent).toContain('Documents pending');
    expect(action('Request re-upload').disabled).toBe(true);
  });

  it('rejects the application with the code and comment from the dialog', async () => {
    dialogResult = { reason_code: 'R-DOC-01', comment: 'Documents unusable' };
    await show(detail([UPLOADED]));
    action('Reject application').click();
    expect(open).toHaveBeenCalledWith(expect.anything(), expect.objectContaining({ data: { applicationId: 'APP-000011', policyVersion: 3 } }));
    const request = http.expectOne('/api/v1/applications/APP-000011/reject');
    expect(request.request.body).toEqual({ reason_code: 'R-DOC-01', comment: 'Documents unusable' });
    request.flush({ id: 'APP-000011', state: 'REJECTED', loan_id: null });
    reload(detail([UPLOADED], 'REJECTED'));
    expect(root.querySelector('tl-status-chip')?.textContent).toContain('Rejected');
  });

  it.each([undefined, ''])('sends nothing when the reject application dialog is cancelled (%j)', async (cancelled) => {
    dialogResult = cancelled;
    await show(detail([UPLOADED]));
    action('Reject application').click();
    http.expectNone((r) => r.url.endsWith('/reject'));
  });

  it('shows the API message and stays on the page when an action fails', async () => {
    await show(detail([VERIFIED], 'DOCS_VERIFIED'));
    action('Approve').click();
    http.expectOne('/api/v1/applications/APP-000011/approve').flush(
      { code: 'INVALID_STATE_TRANSITION', message: 'Only DOCS_VERIFIED applications can be approved' },
      { status: 409, statusText: 'Conflict' },
    );
    harness.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Only DOCS_VERIFIED applications can be approved');
    expect(action('Approve').disabled).toBe(false);
  });

  it('shows a not-found message for an unknown application', async () => {
    await harness.navigateByUrl('/workbench/APP-000011', ApplicationReviewPage);
    http.expectOne('/api/v1/applications/APP-000011').flush({ code: 'NOT_FOUND', message: 'nope' }, { status: 404, statusText: 'Not Found' });
    harness.detectChanges();
    expect((harness.routeNativeElement as HTMLElement).querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
  });

  it('shows a load error when refreshing after an action fails', async () => {
    await show(detail([UPLOADED, VERIFIED]));
    (root.querySelector('button[aria-label="Verify PAN card"]') as HTMLButtonElement).click();
    http
      .expectOne('/api/v1/applications/APP-000011/documents/d1/verify')
      .flush({ ...UPLOADED, status: 'VERIFIED', application_state: 'DOCS_VERIFIED' });
    http.expectOne('/api/v1/applications/APP-000011').flush({}, { status: 500, statusText: 'Server Error' });
    harness.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
  });

  it('reloads the application from Try again after a failed load', async () => {
    await harness.navigateByUrl('/workbench/APP-000011', ApplicationReviewPage);
    http.expectOne('/api/v1/applications/APP-000011').flush({}, { status: 500, statusText: 'Server Error' });
    harness.detectChanges();
    root = harness.routeNativeElement as HTMLElement;
    (root.querySelector('button.retry') as HTMLButtonElement).click();
    reload(detail([UPLOADED]));
    expect(root.textContent).toContain('Asha Verma');
  });

  it('says so when the decision recorded no reason codes', async () => {
    const base = detail([UPLOADED]);
    await show({ ...base, decision: { ...base.decision, reason_codes: [] } });
    expect(root.textContent).toContain('The decision recorded no reason codes.');
  });
});
