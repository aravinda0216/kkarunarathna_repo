import {
  addDecimal,
  compareDecimal,
  fromPaise,
  isDecimalString,
  normalizeDecimal,
  parseDecimal,
  toPaise,
} from './decimal-string';

describe('decimal-string', () => {
  it('parses plain decimals only', () => {
    expect(parseDecimal('12.50')).toEqual({ negative: false, whole: '12', fraction: '50' });
    expect(parseDecimal('-3')).toEqual({ negative: true, whole: '3', fraction: '' });
    expect(parseDecimal(' 7 ')).not.toBeNull();
    for (const bad of ['', 'abc', '1e5', '1,000', '1.', '.5', '--1']) {
      expect(parseDecimal(bad)).toBeNull();
    }
  });

  it('validates decimal strings with a decimal-place limit', () => {
    expect(isDecimalString('100')).toBe(true);
    expect(isDecimalString('100.25')).toBe(true);
    expect(isDecimalString('100.255')).toBe(false);
    expect(isDecimalString('100.255', 3)).toBe(true);
    expect(isDecimalString('-1')).toBe(false);
    expect(isDecimalString('x')).toBe(false);
  });

  it('converts to paise with round-half-up', () => {
    expect(toPaise('1500000.00')).toBe(150000000n);
    expect(toPaise('999.5')).toBe(99950n);
    expect(toPaise('10.005')).toBe(1001n);
    expect(toPaise('10.004')).toBe(1000n);
    expect(toPaise('-10.005')).toBe(-1001n);
    expect(toPaise('abc')).toBeNull();
  });

  it('formats paise as a 2 dp string', () => {
    expect(fromPaise(150000000n)).toBe('1500000.00');
    expect(fromPaise(5n)).toBe('0.05');
    expect(fromPaise(-1250n)).toBe('-12.50');
  });

  it('normalises, compares and adds without floats', () => {
    expect(normalizeDecimal('999.5')).toBe('999.50');
    expect(normalizeDecimal('x')).toBeNull();
    expect(compareDecimal('1.10', '1.1')).toBe(0);
    expect(compareDecimal('0.1', '0.2')).toBe(-1);
    expect(compareDecimal('2', '0.2')).toBe(1);
    expect(compareDecimal('x', '1')).toBeNull();
    expect(compareDecimal('1', 'x')).toBeNull();
    expect(addDecimal('0.10', '0.20')).toBe('0.30');
    expect(addDecimal('x', '1')).toBeNull();
    expect(addDecimal('1', 'x')).toBeNull();
  });
});
