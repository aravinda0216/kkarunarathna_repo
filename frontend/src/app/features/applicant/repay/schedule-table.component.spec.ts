import { TestBed } from '@angular/core/testing';
import { ScheduleTableComponent } from './schedule-table.component';
import { INSTALMENTS } from './repay.fixtures';

describe('ScheduleTableComponent', () => {
  function render(): HTMLElement {
    const fixture = TestBed.createComponent(ScheduleTableComponent);
    fixture.componentRef.setInput('instalments', INSTALMENTS);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('lists every instalment with due date, EMI, principal, interest and closing balance (F195)', () => {
    const rows = render().querySelectorAll('tbody tr');
    expect(rows).toHaveLength(INSTALMENTS.length);
    const second = Array.from(rows[1]?.querySelectorAll('td') ?? []).map((c) => c.textContent?.trim());
    expect(second.slice(0, 6)).toEqual([
      '2',
      '29 Nov 2026',
      '₹1,36,000.00',
      '₹1,33,600.00',
      '₹2,400.00',
      '₹1,33,900.00',
    ]);
  });

  it('writes the payment status as text and flags overdue instalments in words (F195)', () => {
    const rows = render().querySelectorAll('tbody tr');
    expect(rows[0]?.querySelector('td:last-child')?.textContent).toContain('Paid');
    expect(rows[1]?.querySelector('td:last-child')?.textContent).toContain('Partly paid');
    expect(rows[1]?.querySelector('td:last-child')?.textContent).toContain('Overdue');
    expect(rows[2]?.querySelector('td:last-child')?.textContent).toContain('Unpaid');
    expect(rows[2]?.querySelector('td:last-child')?.textContent).not.toContain('Overdue');
  });

  it('scrolls inside a keyboard-focusable labelled region (F197)', () => {
    const wrap = render().querySelector('.sched-scroll');
    expect(wrap?.getAttribute('tabindex')).toBe('0');
    expect(wrap?.getAttribute('role')).toBe('region');
    expect(wrap?.getAttribute('aria-label')).toBe('Repayment schedule table');
  });
});
