import { Pipe, type PipeTransform } from '@angular/core';

const PAN_PATTERN = /^[A-Z]{5}\d{4}[A-Z]$/;
const MASKED_PAN_PATTERN = /^X{5}\d{4}X$/;

/** Masks a PAN keeping only the four digits: 'ABCDE1234F' -> 'XXXXX1234X'. */
@Pipe({ name: 'maskPan' })
export class MaskPanPipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    if (value === null || value === undefined || value === '') {
      return '';
    }
    const pan = value.trim().toUpperCase();
    if (MASKED_PAN_PATTERN.test(pan)) {
      return pan;
    }
    if (!PAN_PATTERN.test(pan)) {
      return 'X'.repeat(10);
    }
    return `XXXXX${pan.slice(5, 9)}X`;
  }
}
