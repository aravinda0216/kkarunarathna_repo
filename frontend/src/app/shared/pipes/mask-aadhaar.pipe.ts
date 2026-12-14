import { Pipe, type PipeTransform } from '@angular/core';

const AADHAAR_PATTERN = /^[0-9X]{12}$/;

/** Masks an Aadhaar number keeping the last four digits: '123456789012' -> 'XXXX XXXX 9012'. */
@Pipe({ name: 'maskAadhaar' })
export class MaskAadhaarPipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    if (value === null || value === undefined || value === '') {
      return '';
    }
    const digits = value.replace(/\s+/g, '').toUpperCase();
    if (!AADHAAR_PATTERN.test(digits)) {
      return 'XXXX XXXX XXXX';
    }
    return `XXXX XXXX ${digits.slice(8)}`;
  }
}
