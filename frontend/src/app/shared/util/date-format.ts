const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'] as const;
const ISO = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/;

/** '2026-12-07T10:42:00Z' -> '7 Dec 2026'; read from the text so no time zone shifts the day. */
export function formatDate(value: string | null | undefined): string {
  const match = value ? ISO.exec(value) : null;
  const month = match ? MONTHS[Number(match[2]) - 1] : undefined;
  return match && month ? `${Number(match[3])} ${month} ${match[1]}` : '';
}

/** '2026-12-07T10:42:00Z' -> '7 Dec 2026, 10:42 UTC' (date only when the time is missing). */
export function formatDateTime(value: string | null | undefined): string {
  const match = value ? ISO.exec(value) : null;
  if (!match) {
    return '';
  }
  const date = formatDate(value);
  return match[4] ? `${date}, ${match[4]}:${match[5]} UTC` : date;
}
