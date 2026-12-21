/** Maps a rejected POST /policies (422 VALIDATION_ERROR, details.errors) onto the editor forms. */
import { ApiError } from '../../core/http/api-error';
import type { PolicyValidationError } from '../../core/models/policy.models';
import type { ProductEntry } from './policy-editor.store';

export interface AppliedErrors {
  /** Errors with no matching product field; they are listed in the page alert instead. */
  readonly unmatched: readonly PolicyValidationError[];
  /** Codes of the products that received at least one field error. */
  readonly codes: readonly string[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function toValidationError(item: unknown): PolicyValidationError | null {
  if (!isRecord(item) || typeof item['field'] !== 'string' || typeof item['message'] !== 'string') {
    return null;
  }
  const code = item['product_code'];
  return { product_code: typeof code === 'string' ? code : null, field: item['field'], message: item['message'] };
}

/** The per-field errors of a 422 response, or null when the failure is anything else. */
export function parsePublishErrors(error: unknown): PolicyValidationError[] | null {
  if (!(error instanceof ApiError) || error.status !== 422) {
    return null;
  }
  const errors = error.details['errors'];
  if (!Array.isArray(errors)) {
    return null;
  }
  return errors.map(toValidationError).filter((item): item is PolicyValidationError => item !== null);
}

/** Sets each error on its control (`required_documents[0].x` maps to `required_documents`). */
export function applyServerErrors(
  products: readonly ProductEntry[],
  errors: readonly PolicyValidationError[],
): AppliedErrors {
  const unmatched: PolicyValidationError[] = [];
  const codes = new Set<string>();
  for (const error of errors) {
    const entry = products.find((product) => product.code === error.product_code);
    const key = /^[a-z_]+/.exec(error.field)?.[0] ?? '';
    const control = entry !== undefined && key in entry.form.controls ? entry.form.get(key) : null;
    if (entry === undefined || control === null) {
      unmatched.push(error);
      continue;
    }
    control.setErrors({ server: error.message });
    control.markAsTouched();
    codes.add(entry.code);
  }
  return { unmatched, codes: [...codes] };
}

export function describeError(error: PolicyValidationError): string {
  return `${error.product_code ?? 'Policy'} · ${error.field}: ${error.message}`;
}
