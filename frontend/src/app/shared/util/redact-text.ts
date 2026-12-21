import { MaskAadhaarPipe } from '../pipes/mask-aadhaar.pipe';
import { MaskPanPipe } from '../pipes/mask-pan.pipe';

const PAN_IN_TEXT = /(?<![A-Za-z0-9])[A-Za-z]{5}\d{4}[A-Za-z](?![A-Za-z0-9])/g;
const AADHAAR_IN_TEXT = /(?<![\dA-Za-z])\d{4}[\s-]?\d{4}[\s-]?\d{4}(?![\dA-Za-z])/g;

const maskPan = new MaskPanPipe();
const maskAadhaar = new MaskAadhaarPipe();

/**
 * Defensive display redaction (learned rule 1): masks any PAN or Aadhaar-shaped token inside
 * free text, accepting lowercase PAN and space/hyphen separated Aadhaar. Null-safe.
 */
export function redactPii(text: string | null | undefined): string {
  if (text === null || text === undefined) {
    return '';
  }
  return text
    .replace(AADHAAR_IN_TEXT, (token) => maskAadhaar.transform(token.replace(/[\s-]/g, '')))
    .replace(PAN_IN_TEXT, (token) => maskPan.transform(token));
}
