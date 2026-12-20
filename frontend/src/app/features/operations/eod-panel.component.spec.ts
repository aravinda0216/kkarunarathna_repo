import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { errorInterceptor } from '../../core/http/error.interceptor';
import type { EodResult } from '../../core/models/operations.models';
import { EodPanelComponent } from './eod-panel.component';

const URL = '/api/v1/operations/eod';
const RESULT: EodResult = {
  business_date: '2027-01-11',
  loans_processed: 5,
  bucket_changes: 2,
  changes: [
    { loan_id: 'LN-000002', from_bucket: 'DPD_30', to_bucket: 'DPD_60', dpd: 34 },
    { loan_id: 'LN-000004', from_bucket: 'DPD_90', to_bucket: 'NPA', dpd: 94 },
  ],
  counts_by_bucket: { CURRENT: 1, DPD_30: 0, DPD_60: 1, DPD_90: 1, NPA: 2 },
  last_eod_run_at: '2027-01-11T09:00:00Z',
};

describe('EodPanelComponent', () => {
  let fixture: ComponentFixture<EodPanelComponent>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(EodPanelComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  const run = (): HTMLButtonElement => root.querySelector('button') as HTMLButtonElement;
  const cells = (table: number): string[] =>
    Array.from(root.querySelectorAll('table')[table]?.querySelectorAll('tbody td, tbody th') ?? []).map((c) => c.textContent?.trim() ?? '');

  it('invites a run before any result exists', () => {
    expect(run().textContent).toContain('Run end-of-day');
    expect(root.textContent).toContain('No end-of-day run in this session yet');
    expect(root.querySelector('table')).toBeNull();
  });

  it('runs end-of-day and shows processed, changes and a count per bucket (AC2)', () => {
    const completed = vi.fn();
    fixture.componentInstance.completed.subscribe(completed);
    run().click();
    fixture.detectChanges();
    expect(run().disabled).toBe(true);
    http.expectOne(URL).flush(RESULT);
    fixture.detectChanges();

    const text = root.textContent ?? '';
    expect(text).toContain('Loans processed');
    expect(text).toContain('11 Jan 2027');
    expect(text).toContain('Bucket changes');
    const headers = Array.from(root.querySelectorAll('table')[0]?.querySelectorAll('th') ?? []).map((h) => h.textContent?.trim());
    expect(headers).toEqual(['Current', 'DPD-30', 'DPD-60', 'DPD-90', 'NPA']);
    expect(cells(0)).toEqual(['1', '0', '1', '1', '2']);
    expect(cells(1).join(' ')).toContain('LN-000002 DPD-30 DPD-60 34');
    expect(cells(1).join(' ')).toContain('LN-000004 DPD-90 NPA 94');
    expect(root.querySelector('[role="status"]')?.textContent).toContain('5');
    expect(completed).toHaveBeenCalledWith(RESULT);
    expect(run().disabled).toBe(false);
  });

  it('omits the changes table when no loan moved bucket', () => {
    run().click();
    http.expectOne(URL).flush({ ...RESULT, bucket_changes: 0, changes: [] });
    fixture.detectChanges();
    expect(root.querySelectorAll('table')).toHaveLength(1);
    expect(root.textContent).toContain('No loan changed bucket');
  });

  it('shows an alert and allows a retry when the run fails', () => {
    run().click();
    http.expectOne(URL).flush({ code: 'INTERNAL_ERROR', message: 'EOD failed' }, { status: 500, statusText: 'x' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('EOD failed');
    expect(run().disabled).toBe(false);
  });
});
