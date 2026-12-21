import { TestBed } from '@angular/core/testing';
import { must } from '../../features/applicant/apply/apply.fixtures';
import { ApplicantMastheadComponent } from './applicant-masthead.component';

describe('ApplicantMastheadComponent', () => {
  it('renders eyebrow, a focusable heading and the optional lede', () => {
    const fixture = TestBed.createComponent(ApplicantMastheadComponent);
    fixture.componentRef.setInput('eyebrow', 'Track');
    fixture.componentRef.setInput('title', 'My applications');
    fixture.componentRef.setInput('subtitle', 'Follow progress');
    fixture.componentRef.setInput('headingId', 'h');
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.eyebrow')?.textContent).toBe('Track');
    const heading = must(root.querySelector('h1'));
    expect(heading.textContent).toBe('My applications');
    expect(heading.id).toBe('h');
    expect(heading.getAttribute('tabindex')).toBe('-1');
    expect(root.querySelector('.lede')?.textContent).toBe('Follow progress');
  });

  it('omits the lede without a subtitle', () => {
    const fixture = TestBed.createComponent(ApplicantMastheadComponent);
    fixture.componentRef.setInput('eyebrow', 'Track');
    fixture.componentRef.setInput('title', 'My applications');
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.lede')).toBeNull();
  });
});
