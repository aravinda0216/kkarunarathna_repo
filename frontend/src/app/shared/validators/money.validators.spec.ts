import { FormControl } from '@angular/forms';
import {
  decimalString,
  greaterThanZero,
  maxDecimalPlaces,
  moneyWithinRange,
} from './money.validators';

const run = (validator: ReturnType<typeof decimalString>, value: unknown) =>
  validator(new FormControl(value));

describe('money validators', () => {
  it('decimalString', () => {
    expect(run(decimalString(), '12.5')).toBeNull();
    expect(run(decimalString(), '')).toBeNull();
    expect(run(decimalString(), null)).toBeNull();
    expect(run(decimalString(), 'abc')).toEqual({ decimal: true });
    expect(run(decimalString(), '-5')).toEqual({ decimal: true });
    expect(run(decimalString(), 12)).toBeNull();
  });

  it('greaterThanZero', () => {
    expect(run(greaterThanZero(), '0.01')).toBeNull();
    expect(run(greaterThanZero(), '0')).toEqual({ positive: true });
    expect(run(greaterThanZero(), '0.00')).toEqual({ positive: true });
    expect(run(greaterThanZero(), '-1')).toEqual({ positive: true });
    expect(run(greaterThanZero(), '')).toBeNull();
    expect(run(greaterThanZero(), 'abc')).toBeNull();
  });

  it('maxDecimalPlaces', () => {
    expect(run(maxDecimalPlaces(2), '1.25')).toBeNull();
    expect(run(maxDecimalPlaces(2), '1.255')).toEqual({ decimalPlaces: { places: 2 } });
    expect(run(maxDecimalPlaces(), '1.255')).not.toBeNull();
    expect(run(maxDecimalPlaces(2), 'x')).toBeNull();
    expect(run(maxDecimalPlaces(2), '')).toBeNull();
  });

  it('moneyWithinRange', () => {
    const range = moneyWithinRange('10', '100.50');
    expect(run(range, '10')).toBeNull();
    expect(run(range, '100.50')).toBeNull();
    expect(run(range, '9.99')).toEqual({ range: { min: '10', max: '100.50' } });
    expect(run(range, '100.51')).not.toBeNull();
    expect(run(range, '')).toBeNull();
    expect(run(moneyWithinRange(null, null), '5')).toBeNull();
  });
});
