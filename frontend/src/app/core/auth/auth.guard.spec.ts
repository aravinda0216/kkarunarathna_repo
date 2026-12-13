import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { authGuard, homeRedirectGuard } from './auth.guard';
import { SessionService } from './session.service';

const UNDERWRITER = { id: 'u-underwriter', display_name: 'Vikram Rao', role: 'UNDERWRITER' } as const;

describe('auth guards', () => {
  let harness: RouterTestingHarness;

  beforeEach(async () => {
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'sign-in', children: [] },
          { path: 'workbench', children: [] },
          { path: 'private', canActivate: [authGuard], children: [] },
          { path: '', pathMatch: 'full', canActivate: [homeRedirectGuard], children: [] },
          { path: '**', canActivate: [homeRedirectGuard], children: [] },
        ]),
      ],
    });
    harness = await RouterTestingHarness.create();
  });

  it('redirects an anonymous visitor from a guarded route to /sign-in', async () => {
    await harness.navigateByUrl('/private');
    expect(TestBed.inject(Router).url).toBe('/sign-in');
  });

  it('lets a signed-in user through', async () => {
    TestBed.inject(SessionService).setSession('tok', UNDERWRITER);
    await harness.navigateByUrl('/private');
    expect(TestBed.inject(Router).url).toBe('/private');
  });

  it.each(['/', '/no-such-page'])('sends an anonymous visitor from %s to /sign-in', async (url) => {
    await harness.navigateByUrl(url);
    expect(TestBed.inject(Router).url).toBe('/sign-in');
  });

  it.each(['/', '/no-such-page'])('sends a signed-in user from %s to their role home', async (url) => {
    TestBed.inject(SessionService).setSession('tok', UNDERWRITER);
    await harness.navigateByUrl(url);
    expect(TestBed.inject(Router).url).toBe('/workbench');
  });

  it('treats a token without a user as signed out for the home redirect', async () => {
    TestBed.inject(SessionService).setSession('tok');
    await harness.navigateByUrl('/');
    expect(TestBed.inject(Router).url).toBe('/sign-in');
  });
});
