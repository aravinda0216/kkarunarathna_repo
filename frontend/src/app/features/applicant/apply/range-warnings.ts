import type { CatalogueProduct } from '../../../core/models/catalogue.models';
import { compareDecimal, isDecimalString, normalizeDecimal } from '../../../shared/util/decimal-string';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';

const inr = new InrMoneyPipe();

/** Warning when the amount is outside the product range; null when fine or not yet a number. */
export function amountWarning(value: string, product: CatalogueProduct): string | null {
  const text = value.trim();
  if (!isDecimalString(text) || normalizeDecimal(text) === null) {
    return null;
  }
  const outside =
    compareDecimal(text, product.min_amount) === -1 || compareDecimal(text, product.max_amount) === 1;
  return outside
    ? `This amount is outside the range for this product (${inr.transform(product.min_amount)} - ${inr.transform(product.max_amount)}). You can still submit, but it is likely to be declined.`
    : null;
}

/** Warning when the tenure is outside the product range; null when fine or not yet a whole number. */
export function tenureWarning(value: string, product: CatalogueProduct): string | null {
  const text = value.trim();
  if (!/^\d+$/.test(text)) {
    return null;
  }
  const months = Number(text);
  const outside = months < product.min_tenure_months || months > product.max_tenure_months;
  return outside
    ? `This tenure is outside the range for this product (${product.min_tenure_months} - ${product.max_tenure_months} months). You can still submit, but it is likely to be declined.`
    : null;
}
