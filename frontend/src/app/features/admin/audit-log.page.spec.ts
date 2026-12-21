import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { AuditEntryView } from '../../core/models/admin.models';
import { AuditLogPage } from './audit-log.page';
import { routes } from './audit-log.routes';

function entry(index: number, overrides: Partial<AuditEntryView> = {}): AuditEntryView {
  return {
    id: `AUD-${String(index).padStart(6, '0')}`,
    created_at: '2026-12-12T11:52:00Z',
    business_date: '2026-12-12',
    actor_id: 'u-admin',
    actor_name: 'Arjun Kapoor',
    actor_role: 'ADMIN',
    action: 'DECISION_OVERRIDDEN',
    entity: 'application',
    entity_id: 'APP-000005',
    summary: 'AUTO_REJECT overridden with O-OVR-02',
    changes: null,
    policy_version: 1,
    correlation_id: null,
    ...overrides,
  };
}

describe('AuditLogPage', () => {
  let fixture: ComponentFixture<AuditLogPage>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(AuditLogPage);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function load(items: AuditEntryView[], total = items.length): void {
    const request = http.expectOne((r) => r.url === '/api/v1/admin/audit-log');
    request.flush({ items, total, limit: 50, offset: 0 });
    fixture.detectChanges();
  }

  const rows = (): HTMLTableRowElement[] => Array.from(root.querySelectorAll('tbody tr'));

  it('is the default route of the audit log tab', () => {
    expect(routes[0]?.component).toBe(AuditLogPage);
    load([]);
  });

  it('requests the first page of 50 and shows a loading status (AC3)', () => {
    expect(root.querySelector('.loading')?.getAttribute('role')).toBe('status');
    const request = http.expectOne((r) => r.url === '/api/v1/admin/audit-log');
    expect(request.request.params.get('limit')).toBe('50');
    expect(request.request.params.get('offset')).toBe('0');
    expect(request.request.params.has('action')).toBe(false);
    request.flush({ items: [], total: 0, limit: 50, offset: 0 });
  });

  it('lists timestamp, actor, role, action, entity, entity id and policy version (AC3)', () => {
    load([entry(1)]);
    const headers = Array.from(root.querySelectorAll('thead th')).map((th) => th.textContent?.trim());
    expect(headers).toEqual(['Timestamp', 'Actor', 'Role', 'Action', 'Entity', 'Entity id', 'Policy', 'Summary']);
    const cells = Array.from(rows()[0]?.querySelectorAll('td, th') ?? []).map((c) => c.textContent?.trim());
    expect(cells).toEqual([
      '12 Dec 2026, 11:52 UTC',
      'Arjun Kapoor',
      'Administrator',
      'DECISION_OVERRIDDEN',
      'application',
      'APP-000005',
      'v1',
      'AUTO_REJECT overridden with O-OVR-02',
    ]);
  });

  it('shows System and dashes when the actor and policy version are absent', () => {
    load([entry(1, { actor_name: null, actor_role: null, actor_id: 'system', policy_version: null })]);
    const cells = Array.from(rows()[0]?.querySelectorAll('td, th') ?? []).map((c) => c.textContent?.trim());
    expect(cells[1]).toBe('System');
    expect(cells[2]).toBe('-');
    expect(cells[6]).toBe('-');
  });

  it('never shows a raw PAN or Aadhaar, even in free text (AC4)', () => {
    load([
      entry(1, {
        summary: 'Submitted; PAN ABCDE1234F, Aadhaar 1234 5678 9012 and 123456789012',
        entity_id: 'abcde1234f',
        actor_name: 'Asha 1234-5678-9012',
      }),
    ]);
    const text = root.textContent ?? '';
    expect(text).not.toContain('ABCDE1234F');
    expect(text).not.toContain('abcde1234f');
    expect(text).not.toMatch(/\d{4}[\s-]?\d{4}[\s-]?\d{4}/);
    expect(text).toContain('XXXXX1234X');
    expect(text).toContain('XXXX XXXX 9012');
  });

  it('offers every audit action in the filter and refetches page 1 with the chosen action (AC3)', () => {
    load([entry(1)]);
    const options = Array.from(root.querySelectorAll('#action option')).map((o) => (o as HTMLOptionElement).value);
    expect(options).toHaveLength(16);
    expect(options[0]).toBe('');
    expect(options).toContain('DECISION_OVERRIDDEN');
    const select = root.querySelector('#action') as HTMLSelectElement;
    select.value = 'LOAN_DISBURSED';
    select.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    const request = http.expectOne((r) => r.url === '/api/v1/admin/audit-log');
    expect(request.request.params.get('action')).toBe('LOAN_DISBURSED');
    expect(request.request.params.get('offset')).toBe('0');
    request.flush({ items: [entry(2, { action: 'LOAN_DISBURSED' })], total: 1, limit: 50, offset: 0 });
    fixture.detectChanges();
    expect(rows()).toHaveLength(1);
    expect(rows()[0]?.textContent).toContain('LOAN_DISBURSED');
  });

  it('paginates at 50 per page with an accessible range (AC3)', () => {
    load(Array.from({ length: 50 }, (_, i) => entry(i + 1)), 62);
    expect(rows()).toHaveLength(50);
    expect(root.querySelector('tl-pager .range')?.textContent).toBe('1–50 of 62');
    (root.querySelector('[aria-label="Next page"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    const request = http.expectOne((r) => r.url === '/api/v1/admin/audit-log');
    expect(request.request.params.get('offset')).toBe('50');
    request.flush({ items: Array.from({ length: 12 }, (_, i) => entry(i + 51)), total: 62, limit: 50, offset: 50 });
    fixture.detectChanges();
    expect(rows()).toHaveLength(12);
    expect(root.querySelector('tl-pager .range')?.textContent).toBe('51–62 of 62');
  });

  it('shows an empty state for a filter with no entries', () => {
    load([]);
    expect(root.querySelector('table')).toBeNull();
    expect(root.querySelector('h2')?.textContent).toContain('No audit entries');
  });

  it('shows an alert with retry when the log cannot be loaded', () => {
    http.expectOne((r) => r.url === '/api/v1/admin/audit-log').flush({}, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
    (root.querySelector('button.retry') as HTMLButtonElement).click();
    load([entry(1)]);
    expect(rows()).toHaveLength(1);
  });

  it('does not navigate when the filter form is submitted', () => {
    load([]);
    const event = new Event('submit', { cancelable: true });
    (root.querySelector('form.filters') as HTMLFormElement).dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
  });
});
