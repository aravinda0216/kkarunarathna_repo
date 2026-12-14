import { TestBed } from '@angular/core/testing';
import { StatusChipComponent } from './status-chip.component';

describe('StatusChipComponent', () => {
  it('shows the label as text with an icon for each tone', () => {
    const icons: Record<string, string> = {
      neutral: 'radio_button_unchecked',
      info: 'info',
      success: 'check_circle',
      warning: 'warning',
      error: 'cancel',
    };
    for (const [tone, icon] of Object.entries(icons)) {
      const fixture = TestBed.createComponent(StatusChipComponent);
      fixture.componentRef.setInput('label', 'Verified');
      fixture.componentRef.setInput('tone', tone);
      fixture.detectChanges();
      const el = fixture.nativeElement as HTMLElement;
      expect(el.querySelector('.chip-text')?.textContent).toBe('Verified');
      expect(el.querySelector('mat-icon')?.textContent?.trim()).toBe(icon);
      expect(el.querySelector('.chip')?.classList).toContain(`tone-${tone}`);
    }
  });

  it('defaults to the neutral tone', () => {
    const fixture = TestBed.createComponent(StatusChipComponent);
    fixture.componentRef.setInput('label', 'Draft');
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.tone-neutral')).not.toBeNull();
  });
});
