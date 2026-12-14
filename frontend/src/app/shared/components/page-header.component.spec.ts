import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { PageHeaderComponent } from './page-header.component';

@Component({
  selector: 'tl-host',
  imports: [PageHeaderComponent],
  template: `<tl-page-header title="Applications" subtitle="All submitted"
    ><button type="button">Add</button></tl-page-header
  >`,
})
class HostComponent {}

describe('PageHeaderComponent', () => {
  it('renders title, subtitle and projected actions', () => {
    const fixture = TestBed.createComponent(HostComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('h1')?.textContent).toBe('Applications');
    expect(el.querySelector('.page-subtitle')?.textContent).toBe('All submitted');
    expect(el.querySelector('.page-actions button')?.textContent).toBe('Add');
  });

  it('omits the subtitle when not provided', () => {
    const fixture = TestBed.createComponent(PageHeaderComponent);
    fixture.componentRef.setInput('title', 'Only title');
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.page-subtitle')).toBeNull();
  });
});
