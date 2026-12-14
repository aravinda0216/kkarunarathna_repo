import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes as auditLogRoutes } from './audit-log.routes';
import { routes as portfolioRoutes } from './portfolio.routes';

describe('admin placeholder tabs', () => {
  const cases = [
    {
      name: 'portfolio',
      routes: portfolioRoutes,
      heading: 'Portfolio reports are not available yet',
    },
    { name: 'audit log', routes: auditLogRoutes, heading: 'No audit entries to show yet' },
  ];

  for (const { name, routes, heading } of cases) {
    it(`shows an empty state on the ${name} tab instead of a blank page`, async () => {
      TestBed.configureTestingModule({
        providers: [provideRouter([{ path: 'tab', children: routes }])],
      });
      const harness = await RouterTestingHarness.create('/tab');
      const element = harness.routeNativeElement as HTMLElement;
      expect(element.querySelector('h2')?.textContent?.trim()).toBe(heading);
    });
  }
});
