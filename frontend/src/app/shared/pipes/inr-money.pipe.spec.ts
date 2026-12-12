import { InrMoneyPipe } from './inr-money.pipe';

describe('InrMoneyPipe', () => {
  const pipe = new InrMoneyPipe();

  it.each([
    ['1500000.00', '₹15,00,000.00'],
    ['999.5', '₹999.50'],
    ['1000', '₹1,000.00'],
    ['12345678.9', '₹1,23,45,678.90'],
    ['0', '₹0.00'],
    ['100', '₹100.00'],
    ['8884.88', '₹8,884.88'],
    ['10.005', '₹10.01'],
    ['-1500.5', '-₹1,500.50'],
  ])('formats %s as %s', (input, expected) => {
    expect(pipe.transform(input)).toBe(expected);
  });

  it('returns an empty string for empty or invalid input', () => {
    expect(pipe.transform(null)).toBe('');
    expect(pipe.transform(undefined)).toBe('');
    expect(pipe.transform('')).toBe('');
    expect(pipe.transform('abc')).toBe('');
  });
});
