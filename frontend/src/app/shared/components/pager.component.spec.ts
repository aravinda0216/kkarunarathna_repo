import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { PagerComponent } from './pager.component';

@Component({
  imports: [PagerComponent],
  template: `<tl-pager [total]="total()" [limit]="50" [offset]="offset()" (offsetChange)="offset.set($event)" />`,
})
class Host {
  readonly total = signal(120);
  readonly offset = signal(0);
}

describe('PagerComponent', () => {
  function setup(): { root: HTMLElement; host: Host; click: (label: string) => void } {
    const fixture = TestBed.createComponent(Host);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const click = (label: string): void => {
      (root.querySelector(`[aria-label="${label}"]`) as HTMLButtonElement).click();
      fixture.detectChanges();
    };
    return { root, host: fixture.componentInstance, click };
  }

  it('shows the range and disables Previous on the first page', () => {
    const { root } = setup();
    expect(root.querySelector('.range')?.textContent).toBe('1–50 of 120');
    expect((root.querySelector('[aria-label="Previous page"]') as HTMLButtonElement).disabled).toBe(true);
  });

  it('pages forward and back by the limit and disables Next on the last page', () => {
    const { root, host, click } = setup();
    click('Next page');
    expect(host.offset()).toBe(50);
    click('Next page');
    expect(root.querySelector('.range')?.textContent).toBe('101–120 of 120');
    expect((root.querySelector('[aria-label="Next page"]') as HTMLButtonElement).disabled).toBe(true);
    click('Previous page');
    expect(host.offset()).toBe(50);
  });

  it('shows 0 of 0 when empty', () => {
    const { root, host } = setup();
    host.total.set(0);
    TestBed.tick();
    expect(root.querySelector('.range')?.textContent).toBe('0 of 0');
  });
});
