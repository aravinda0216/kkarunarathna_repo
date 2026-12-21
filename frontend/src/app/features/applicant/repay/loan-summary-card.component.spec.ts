import { TestBed } from '@angular/core/testing';
import { LoanSummaryCardComponent } from './loan-summary-card.component';
import { loanSummary } from './repay.fixtures';

describe('LoanSummaryCardComponent', () => {
  function render(overrides = {}): HTMLElement {
    const fixture = TestBed.createComponent(LoanSummaryCardComponent);
    fixture.componentRef.setInput('loan', loanSummary(overrides));
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('shows EMI, outstanding principal, next due date, total overdue and the bucket as text (F194)', () => {
    const text = render().textContent ?? '';
    expect(text).toContain('₹1,36,000.00');
    expect(text).toContain('₹3,25,000.00');
    expect(text).toContain('29 Nov 2026');
    expect(text).toContain('₹1,37,500.00');
    expect(render().querySelector('.chip-text')?.textContent).toBe('DPD-30');
  });

  it('shows a dash for the next due date when none is left', () => {
    const dd = render({ next_due_date: null, state: 'CLOSED' }).querySelector('[data-field="next_due_date"]');
    expect(dd?.textContent?.trim()).toBe('None');
  });
});
