import { repaymentAmountError, toRepaymentPayload } from './repay-amount';

describe('repaymentAmountError', () => {
  it.each([
    ['', 'Enter an amount'],
    ['   ', 'Enter an amount'],
    ['0', 'Amount must be greater than 0'],
    ['0.00', 'Amount must be greater than 0'],
    ['-500', 'Amount must be greater than 0'],
    ['16967.641', 'Use at most 2 decimal places'],
    ['0.001', 'Use at most 2 decimal places'],
    ['1,500', 'Enter a valid amount'],
    ['abc', 'Enter a valid amount'],
    ['1e3', 'Enter a valid amount'],
  ])('rejects %j with "%s"', (text, message) => {
    expect(repaymentAmountError(text)).toBe(message);
  });

  it.each(['16967.64', '1', '0.01', ' 250.5 ', '99999999999999999999.99'])('accepts %j', (text) => {
    expect(repaymentAmountError(text)).toBeNull();
  });
});

describe('toRepaymentPayload', () => {
  it('normalises to a 2 dp decimal string without floating point', () => {
    expect(toRepaymentPayload(' 250.5 ')).toEqual({ amount: '250.50' });
    expect(toRepaymentPayload('99999999999999999999.9')).toEqual({ amount: '99999999999999999999.90' });
  });

  it('returns null for an invalid amount', () => {
    expect(toRepaymentPayload('0')).toBeNull();
  });
});
