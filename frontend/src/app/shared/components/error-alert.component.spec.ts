import { TestBed } from '@angular/core/testing';
import { ErrorAlertComponent } from './error-alert.component';

describe('ErrorAlertComponent', () => {
  it('renders nothing without a message', () => {
    const fixture = TestBed.createComponent(ErrorAlertComponent);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')).toBeNull();
  });

  it('renders an alert region with message and details', () => {
    const fixture = TestBed.createComponent(ErrorAlertComponent);
    fixture.componentRef.setInput('message', 'Could not save');
    fixture.componentRef.setInput('title', 'Problem');
    fixture.componentRef.setInput('details', ['Amount is required', 'Tenure is too long']);
    fixture.detectChanges();
    const alert = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alert?.textContent).toContain('Problem');
    expect(alert?.textContent).toContain('Could not save');
    expect(alert?.querySelectorAll('li').length).toBe(2);
  });

  it('uses the default title and omits an empty detail list', () => {
    const fixture = TestBed.createComponent(ErrorAlertComponent);
    fixture.componentRef.setInput('message', 'Oops');
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.alert-title')?.textContent).toBe('Error');
    expect(el.querySelector('ul')).toBeNull();
  });
});
