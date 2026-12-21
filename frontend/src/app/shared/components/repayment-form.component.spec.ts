import { TestBed } from '@angular/core/testing';
import { RepaymentFormComponent } from './repayment-form.component';

function setup(max: string | null = null) {
  const fixture = TestBed.createComponent(RepaymentFormComponent);
  fixture.componentRef.setInput('maxAmount', max);
  const emitted: string[] = [];
  fixture.componentInstance.submitted.subscribe((v) => emitted.push(v));
  fixture.detectChanges();
  const el = fixture.nativeElement as HTMLElement;
  const type = (value: string) => {
    const input = el.querySelector('input') as HTMLInputElement;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  };
  const submit = () => {
    el.querySelector('form')?.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
  };
  return { fixture, el, emitted, type, submit };
}

describe('RepaymentFormComponent', () => {
  it('emits a normalised decimal string for a valid amount', () => {
    const { emitted, type, submit } = setup('9000.00');
    type('8884.8');
    submit();
    expect(emitted).toEqual(['8884.80']);
  });

  it('requires an amount', () => {
    const { el, emitted, submit } = setup();
    submit();
    expect(emitted).toEqual([]);
    expect(el.textContent).toContain('Enter an amount');
  });

  it('rejects non-numeric and over-precise amounts', () => {
    const { el, emitted, type, submit } = setup();
    type('abc');
    submit();
    expect(el.textContent).toContain('at most 2 decimal places');
    type('1.234');
    submit();
    expect(el.textContent).toContain('at most 2 decimal places');
    expect(emitted).toEqual([]);
  });

  it('rejects zero', () => {
    const { el, emitted, type, submit } = setup();
    type('0');
    submit();
    expect(el.textContent).toContain('greater than 0');
    expect(emitted).toEqual([]);
  });

  it('rejects amounts above the maximum', () => {
    const { el, emitted, type, submit } = setup('100.00');
    type('100.01');
    submit();
    expect(el.textContent).toContain('exceeds the payable balance');
    expect(emitted).toEqual([]);
  });

  it('accepts any amount when no maximum is set and respects busy state', () => {
    const { fixture, el, emitted, type, submit } = setup(null);
    type('99999999');
    submit();
    expect(emitted).toEqual(['99999999.00']);
    fixture.componentRef.setInput('busy', true);
    fixture.detectChanges();
    expect(el.querySelector('button')?.disabled).toBe(true);
  });

  it('re-validates the amount when the maximum changes', () => {
    const { fixture, el, type, submit } = setup('100.00');
    type('150.00');
    submit();
    expect(el.textContent).toContain('exceeds the payable balance');
    fixture.componentRef.setInput('maxAmount', '200.00');
    fixture.detectChanges();
    expect(fixture.componentInstance.amount.valid).toBe(true);
    fixture.componentRef.setInput('maxAmount', '120.00');
    fixture.detectChanges();
    expect(fixture.componentInstance.amount.hasError('range')).toBe(true);
  });
});
