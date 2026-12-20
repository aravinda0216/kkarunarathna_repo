import { CATALOGUE, must } from './apply.fixtures';
import { amountWarning, tenureWarning } from './range-warnings';

const product = must(CATALOGUE.products[0]);

describe('range warnings (AMD-001: non-blocking)', () => {
  it('warns when the amount is outside the product range', () => {
    expect(amountWarning('2000000', product)).toContain('₹50,000.00 - ₹15,00,000.00');
    expect(amountWarning('49999.99', product)).not.toBeNull();
  });

  it('does not warn inside the range, on the bounds, or for unusable input', () => {
    expect(amountWarning('50000', product)).toBeNull();
    expect(amountWarning('1500000.00', product)).toBeNull();
    expect(amountWarning('', product)).toBeNull();
    expect(amountWarning('abc', product)).toBeNull();
  });

  it('warns when the tenure is outside the product range', () => {
    expect(tenureWarning('72', product)).toContain('12 - 60 months');
    expect(tenureWarning('6', product)).not.toBeNull();
  });

  it('does not warn for in-range, empty or non-numeric tenure', () => {
    expect(tenureWarning('12', product)).toBeNull();
    expect(tenureWarning('60', product)).toBeNull();
    expect(tenureWarning('', product)).toBeNull();
    expect(tenureWarning('1x', product)).toBeNull();
  });
});
