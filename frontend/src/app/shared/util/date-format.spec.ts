import { formatDate, formatDateTime } from './date-format';

describe('date formatting', () => {
  it('formats the date part without time zone shifts', () => {
    expect(formatDate('2026-12-07T23:59:00Z')).toBe('7 Dec 2026');
    expect(formatDate('2026-01-31')).toBe('31 Jan 2026');
  });

  it('formats date and UTC time', () => {
    expect(formatDateTime('2026-12-07T10:42:05Z')).toBe('7 Dec 2026, 10:42 UTC');
    expect(formatDateTime('2026-12-07')).toBe('7 Dec 2026');
  });

  it('returns an empty string for missing or malformed input', () => {
    expect(formatDate(null)).toBe('');
    expect(formatDate('')).toBe('');
    expect(formatDate('yesterday')).toBe('');
    expect(formatDate('2026-13-01')).toBe('');
    expect(formatDateTime(undefined)).toBe('');
  });
});
