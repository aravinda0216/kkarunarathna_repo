import { redactPii } from './redact-text';

describe('redactPii', () => {
  it('masks a PAN inside free text, any case', () => {
    expect(redactPii('KYC for ABCDE1234F done')).toBe('KYC for XXXXX1234X done');
    expect(redactPii('pan abcde1234f')).toBe('pan XXXXX1234X');
  });

  it('masks Aadhaar with spaces, hyphens or none', () => {
    expect(redactPii('id 1234 5678 9012')).toBe('id XXXX XXXX 9012');
    expect(redactPii('id 1234-5678-9012')).toBe('id XXXX XXXX 9012');
    expect(redactPii('id 123456789012.')).toBe('id XXXX XXXX 9012.');
  });

  it('leaves ordinary text, ids and short numbers alone', () => {
    expect(redactPii('Loan LN-000006 for 250000.00')).toBe('Loan LN-000006 for 250000.00');
  });

  it('returns an empty string for null or undefined', () => {
    expect(redactPii(null)).toBe('');
    expect(redactPii(undefined)).toBe('');
  });
});
