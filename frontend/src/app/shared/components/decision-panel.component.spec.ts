import { TestBed } from '@angular/core/testing';
import type { DecisionOutcome } from '../../core/models/enums';
import { DecisionPanelComponent } from './decision-panel.component';

function render(outcome: DecisionOutcome, messages: string[] = [], codes: string[] = []) {
  const fixture = TestBed.createComponent(DecisionPanelComponent);
  fixture.componentRef.setInput('outcome', outcome);
  fixture.componentRef.setInput('messages', messages);
  fixture.componentRef.setInput('reasonCodes', codes);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('DecisionPanelComponent', () => {
  it.each([
    ['AUTO_APPROVE', 'Auto approved', 'tone-success'],
    ['AUTO_REJECT', 'Auto rejected', 'tone-error'],
    ['MANUAL_REVIEW', 'Manual review', 'tone-warning'],
    ['APPROVE', 'Approved', 'tone-success'],
    ['REJECT', 'Rejected', 'tone-error'],
    ['OVERRIDE', 'Overridden', 'tone-info'],
  ] as const)('shows %s as "%s"', (outcome, label, tone) => {
    const el = render(outcome);
    expect(el.querySelector('.chip-text')?.textContent).toBe(label);
    expect(el.querySelector(`.${tone}`)).not.toBeNull();
  });

  it('lists customer messages and reason codes', () => {
    const el = render('AUTO_REJECT', ['Income too low'], ['R-INC-01', 'R-AMT-01']);
    expect(el.querySelector('.decision-messages li')?.textContent).toBe('Income too low');
    expect(el.querySelector('.decision-codes')?.textContent).toContain('R-INC-01, R-AMT-01');
  });

  it('omits empty message and code lists', () => {
    const el = render('APPROVE');
    expect(el.querySelector('.decision-messages')).toBeNull();
    expect(el.querySelector('.decision-codes')).toBeNull();
  });
});
