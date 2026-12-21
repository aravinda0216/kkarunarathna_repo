/** Typed reactive form per reason code: the code is fixed, both texts are editable and required. */
import { FormControl, FormGroup } from '@angular/forms';
import type { ReasonCode } from '../../core/models/policy.models';
import { POLICY_MESSAGES, REASON_TEXT_MAX, requiredText, textWithin } from './policy-validators';

export interface ReasonCodeControls {
  internal_description: FormControl<string>;
  customer_message: FormControl<string>;
}

export type ReasonCodeForm = FormGroup<ReasonCodeControls>;

export interface ReasonCodeEntry {
  readonly code: string;
  /** True for codes the rules engine emits; their delete control is disabled. */
  readonly required: boolean;
  readonly form: ReasonCodeForm;
}

function textControl(value: string): FormControl<string> {
  return new FormControl(value, {
    nonNullable: true,
    validators: [requiredText(POLICY_MESSAGES.reasonRequired), textWithin(REASON_TEXT_MAX, POLICY_MESSAGES.reasonLength)],
  });
}

export function createReasonCodeEntry(reasonCode: ReasonCode, required: boolean): ReasonCodeEntry {
  const form = new FormGroup<ReasonCodeControls>({
    internal_description: textControl(reasonCode.internal_description),
    customer_message: textControl(reasonCode.customer_message),
  });
  return { code: reasonCode.code, required, form };
}

/** Number of text fields currently showing an error. */
export function reasonCodeErrorCount(form: ReasonCodeForm): number {
  return Object.values(form.controls).filter((item) => item.errors !== null).length;
}

/** Rebuilds the API reason code from an entry; call only for a valid form. */
export function toReasonCode(entry: ReasonCodeEntry): ReasonCode {
  const { internal_description, customer_message } = entry.form.getRawValue();
  return { code: entry.code, internal_description: internal_description.trim(), customer_message: customer_message.trim() };
}
