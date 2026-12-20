import { FormControl, type AbstractControl } from '@angular/forms';
import type { ProductEntry } from './policy-editor.store';
import {
  POLICY_MESSAGES,
  PRODUCT_CODE_PATTERN,
  codeShape,
  notIn,
  requiredText,
} from './policy-validators';
import { createBlankProductForm } from './product-form.factory';

/**
 * A product added in the editor: an empty form plus an editable product code that must match the
 * backend pattern and differ from every other product's code (`otherCodes` excludes `self`).
 */
export function createNewProductEntry(otherCodes: (self: AbstractControl) => readonly string[]): ProductEntry {
  const codeControl = new FormControl('', {
    nonNullable: true,
    validators: [
      requiredText(),
      codeShape(PRODUCT_CODE_PATTERN, POLICY_MESSAGES.productCodeFormat),
      notIn(otherCodes, POLICY_MESSAGES.productCodeUnique, 'unique'),
    ],
  });
  return {
    form: createBlankProductForm(),
    codeControl,
    get code(): string {
      return codeControl.value.trim();
    },
  };
}
