import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { PolicyTabsComponent } from './policy-tabs.component';

describe('PolicyTabsComponent', () => {
  let fixture: ComponentFixture<PolicyTabsComponent>;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    fixture = TestBed.createComponent(PolicyTabsComponent);
  });

  function links(): HTMLAnchorElement[] {
    return Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('a'));
  }

  it('links Products, Reason codes and History and marks the current section', () => {
    fixture.componentRef.setInput('current', 'history');
    fixture.detectChanges();
    expect(links().map((a) => a.textContent?.trim())).toEqual(['Products', 'Reason codes', 'History']);
    expect(links().map((a) => a.getAttribute('href'))).toEqual([
      '/policy',
      '/policy?tab=reason-codes',
      '/policy/history',
    ]);
    expect(links().map((a) => a.getAttribute('aria-current'))).toEqual([null, null, 'page']);
    fixture.componentRef.setInput('current', 'products');
    fixture.detectChanges();
    expect(links().map((a) => a.getAttribute('aria-current'))).toEqual(['page', null, null]);
    fixture.componentRef.setInput('current', 'reason-codes');
    fixture.detectChanges();
    expect(links().map((a) => a.getAttribute('aria-current'))).toEqual([null, 'page', null]);
  });
});
