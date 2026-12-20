import { FormControl } from '@angular/forms';
import {
  advanceDaysError,
  advanceDaysValidator,
  repaymentAmountError,
  repaymentAmountValidator,
} from './operations-validators';

describe('repaymentAmountValidator', () => {
  const errorFor = (value: string): string | null => {
    const control = new FormControl(value, { nonNullable: true, validators: [repaymentAmountValidator] });
    return repaymentAmountError(control);
  };

  it.each([
    ['', 'Enter an amount'],
    ['   ', 'Enter an amount'],
    ['0', 'Amount must be greater than 0'],
    ['0.00', 'Amount must be greater than 0'],
    ['-5', 'Amount must be greater than 0'],
    ['10.001', 'Use at most 2 decimal places'],
    ['1e3', 'Enter digits only, for example 8884.88'],
    ['12,000', 'Enter digits only, for example 8884.88'],
    ['abc', 'Enter digits only, for example 8884.88'],
  ])('rejects %j with a message', (value, message) => {
    expect(errorFor(value)).toBe(message);
  });

  it.each(['8884.88', '1', '0.01', '100.5', '007.10'])('accepts %j', (value) => {
    expect(errorFor(value)).toBeNull();
  });
});

describe('advanceDaysValidator', () => {
  const errorFor = (value: number | null): string | null => {
    const control = new FormControl<number | null>(value, { validators: [advanceDaysValidator] });
    return advanceDaysError(control);
  };

  it.each([
    [null, 'Enter a number of days'],
    [0, 'Days must be between 1 and 366'],
    [-3, 'Days must be between 1 and 366'],
    [367, 'Days must be between 1 and 366'],
    [2.5, 'Enter a whole number of days'],
  ])('rejects %j', (value, message) => {
    expect(errorFor(value)).toBe(message);
  });

  it.each([1, 30, 366])('accepts %j', (value) => {
    expect(errorFor(value)).toBeNull();
  });
});
