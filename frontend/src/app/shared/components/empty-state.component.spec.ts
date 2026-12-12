import { TestBed } from '@angular/core/testing';
import { EmptyStateComponent } from './empty-state.component';

describe('EmptyStateComponent', () => {
  it('renders title, message and a custom icon', () => {
    const fixture = TestBed.createComponent(EmptyStateComponent);
    fixture.componentRef.setInput('title', 'No loans');
    fixture.componentRef.setInput('message', 'Nothing here yet');
    fixture.componentRef.setInput('icon', 'savings');
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('h2')?.textContent).toBe('No loans');
    expect(el.querySelector('.empty-message')?.textContent).toBe('Nothing here yet');
    expect(el.querySelector('mat-icon')?.textContent?.trim()).toBe('savings');
  });

  it('uses the default icon and omits an absent message', () => {
    const fixture = TestBed.createComponent(EmptyStateComponent);
    fixture.componentRef.setInput('title', 'Empty');
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('mat-icon')?.textContent?.trim()).toBe('inbox');
    expect(el.querySelector('.empty-message')).toBeNull();
  });
});
