import { Pipe, type PipeTransform } from '@angular/core';
import { normalizeDecimal } from '../util/decimal-string';

/** Groups digits the Indian way: last three, then pairs (1234567 -> 12,34,567). */
function groupIndian(whole: string): string {
  if (whole.length <= 3) {
    return whole;
  }
  const head = whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ',');
  return `${head},${whole.slice(-3)}`;
}

/** Formats a decimal string as rupees with Indian grouping, e.g. '1500000.00' -> '₹15,00,000.00'. */
@Pipe({ name: 'inrMoney' })
export class InrMoneyPipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    if (value === null || value === undefined || value === '') {
      return '';
    }
    const normalised = normalizeDecimal(value);
    if (normalised === null) {
      return '';
    }
    const negative = normalised.startsWith('-');
    const [whole = '0', fraction = '00'] = (negative ? normalised.slice(1) : normalised).split('.');
    return `${negative ? '-' : ''}₹${groupIndian(whole)}.${fraction}`;
  }
}
