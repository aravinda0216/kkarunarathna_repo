import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { AdminTabsComponent } from './admin-tabs.component';

const TAB_LABELS_AND_PATHS: readonly (readonly [string, string])[] = [
  ['Applications', '/admin'],
  ['Portfolio', '/admin/portfolio'],
  ['Audit log', '/admin/audit-log'],
];

describe('AdminTabsComponent', () => {
  let harness: RouterTestingHarness;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'admin',
            component: AdminTabsComponent,
            children: [
              { path: '', pathMatch: 'full', children: [] },
              { path: 'portfolio', children: [] },
              { path: 'audit-log', children: [] },
            ],
          },
        ]),
      ],
    });
    harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/admin');
  });

  it('links to the three admin views in a labelled navigation', () => {
    const root = harness.routeNativeElement as HTMLElement;
    expect(root.querySelector('nav')?.getAttribute('aria-label')).toBe('Admin views');
    const links = Array.from(root.querySelectorAll('nav a'));
    expect(links.map((a) => [a.textContent?.trim(), a.getAttribute('href')])).toEqual(
      TAB_LABELS_AND_PATHS.map(([label, path]) => [label, path]),
    );
  });

  it('marks only the current view with aria-current', async () => {
    await harness.navigateByUrl('/admin/portfolio');
    const current = (harness.routeNativeElement as HTMLElement).querySelectorAll(
      'nav a[aria-current="page"]',
    );
    expect(Array.from(current).map((a) => a.textContent?.trim())).toEqual(['Portfolio']);
    expect(TestBed.inject(Router).url).toBe('/admin/portfolio');
  });

  it('has a single page heading', () => {
    const headings = (harness.routeNativeElement as HTMLElement).querySelectorAll('h1');
    expect(headings).toHaveLength(1);
  });
});
