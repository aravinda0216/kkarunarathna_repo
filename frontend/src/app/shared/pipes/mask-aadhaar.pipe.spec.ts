import { MaskAadhaarPipe } from './mask-aadhaar.pipe';

describe('MaskAadhaarPipe', () => {
  const pipe = new MaskAadhaarPipe();

  it('keeps only the last four digits', () => {
    expect(pipe.transform('123456789012')).toBe('XXXX XXXX 9012');
    expect(pipe.transform('1234 5678 9012')).toBe('XXXX XXXX 9012');
  });

  it('accepts an already masked value', () => {
    expect(pipe.transform('XXXX XXXX 0101')).toBe('XXXX XXXX 0101');
  });

  it('fully masks malformed values and handles empties', () => {
    expect(pipe.transform('1234')).toBe('XXXX XXXX XXXX');
    expect(pipe.transform(null)).toBe('');
    expect(pipe.transform(undefined)).toBe('');
    expect(pipe.transform('')).toBe('');
  });
});
