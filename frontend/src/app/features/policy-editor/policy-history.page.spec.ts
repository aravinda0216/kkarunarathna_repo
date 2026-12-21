import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import type { PolicyVersionSummary } from '../../core/models/policy.models';
import { PolicyHistoryPage } from './policy-history.page';

const V1: PolicyVersionSummary = {
  version: 1,
  status: 'SUPERSEDED',
  published_by: 'system',
  published_by_name: null,
  published_at: '2026-12-12T09:00:00Z',
  change_note: 'Initial policy loaded from policy-v1.json',
  source: 'SEED',
};
const V2: PolicyVersionSummary = {
  version: 2,
  status: 'SUPERSEDED',
  published_by: 'u-policy-manager',
  published_by_name: 'Priya Nair',
  published_at: '2026-12-12T11:20:00Z',
  change_note: 'Lower VEHICLE rate',
  source: 'EDITOR',
};
const V3: PolicyVersionSummary = { ...V2, version: 3, status: 'ACTIVE', published_at: '2026-12-13T08:05:00Z', change_note: 'Raise PERSONAL income' };

describe('PolicyHistoryPage', () => {
  let fixture: ComponentFixture<PolicyHistoryPage>;
  let http: HttpTestingController;
  let root: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(PolicyHistoryPage);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function flush(items: PolicyVersionSummary[], total = items.length): void {
    http.expectOne((req) => req.url === '/api/v1/policies' && req.params.get('limit') === '100').flush({ items, total, limit: 100, offset: 0 });
    fixture.detectChanges();
  }

  function rows(): HTMLElement[] {
    return Array.from(root.querySelectorAll<HTMLElement>('tr.mat-mdc-row'));
  }

  it('shows a loading status first', () => {
    expect(root.querySelector('[role="status"]')?.textContent).toContain('Loading');
    flush([]);
  });

  it('AC3: lists versions newest first with version, status, publisher, time and note', () => {
    flush([V1, V3, V2]);
    expect(rows().map((row) => row.querySelector('.badge')?.textContent?.trim())).toEqual(['v3', 'v2', 'v1']);
    const newest = rows()[0]?.textContent ?? '';
    expect(newest).toContain('Active');
    expect(newest).toContain('Priya Nair');
    expect(newest).toContain('13 Dec 2026, 08:05 UTC');
    expect(newest).toContain('Raise PERSONAL income');
    const oldest = rows()[2]?.textContent ?? '';
    expect(oldest).toContain('Superseded');
    expect(oldest).toContain('System (seed)');
    expect(oldest).toContain('Initial policy loaded from policy-v1.json');
    expect(Array.from(root.querySelectorAll('th')).map((th) => th.textContent?.trim())).toEqual([
      'Version',
      'Status',
      'Published by',
      'Published at',
      'Change note',
      'Actions',
    ]);
  });

  it('AC4: superseded rows link to their read-only view; the active row is marked Current', () => {
    flush([V3, V2, V1]);
    const links = Array.from(root.querySelectorAll('tbody a')).map((a) => [a.textContent?.trim(), a.getAttribute('href')]);
    expect(links).toEqual([
      ['View v2', '/policy/versions/2'],
      ['View v1', '/policy/versions/1'],
    ]);
    expect(rows()[0]?.querySelector('.current')?.textContent).toContain('Current');
    expect(root.querySelector('.version dd')?.textContent?.trim()).toBe('v3');
  });

  it('notes when more versions exist than are shown', () => {
    flush([V3], 120);
    expect(root.querySelector('.more')?.textContent).toContain('1 of 120');
  });

  it('shows an empty state when nothing was published', () => {
    flush([]);
    expect(root.querySelector('tl-empty-state')?.textContent).toContain('No versions yet');
    expect(root.querySelector('table')).toBeNull();
  });

  it('offers a retry when the history cannot be loaded', () => {
    http.expectOne((req) => req.url === '/api/v1/policies').flush({}, { status: 500, statusText: 'Error' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Could not load the history');
    root.querySelector<HTMLButtonElement>('.retry')?.click();
    flush([V1]);
    expect(rows()).toHaveLength(1);
  });
});
