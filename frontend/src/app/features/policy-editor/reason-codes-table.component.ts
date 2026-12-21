import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, type FormGroupDirective } from '@angular/forms';
import { ErrorStateMatcher } from '@angular/material/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import type { NewReasonCode } from './policy-editor.store';
import {
  POLICY_MESSAGES,
  REASON_CODE_PATTERN,
  REASON_TEXT_MAX,
  ShowOnInvalidErrorStateMatcher,
  codeShape,
  firstErrorMessage,
  normaliseReasonCode,
  notIn,
  requiredText,
  textWithin,
} from './policy-validators';
import type { ReasonCodeEntry } from './reason-code-form.factory';

export type { NewReasonCode } from './policy-editor.store';

function requiredField(): FormControl<string> {
  return new FormControl('', {
    nonNullable: true,
    validators: [requiredText(POLICY_MESSAGES.reasonRequired), textWithin(REASON_TEXT_MAX, POLICY_MESSAGES.reasonLength)],
  });
}

/**
 * Reason codes of the draft policy (E4-S3): an editable internal description and customer message
 * per code, a delete control (disabled for codes the engine requires) and a form to add a code.
 * It only reports adds and deletes; the store owns the list.
 */
@Component({
  selector: 'tl-reason-codes-table',
  imports: [ReactiveFormsModule, MatButtonModule, MatFormFieldModule, MatIconModule, MatInputModule],
  providers: [{ provide: ErrorStateMatcher, useClass: ShowOnInvalidErrorStateMatcher }],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './reason-codes-table.component.html',
  styleUrl: './reason-codes-table.component.scss',
})
export class ReasonCodesTableComponent {
  readonly entries = input.required<readonly ReasonCodeEntry[]>();
  readonly added = output<NewReasonCode>();
  readonly removed = output<string>();

  /** The add form starts empty, so it reports errors only after a touch or a submit. */
  protected readonly addMatcher = new ErrorStateMatcher();
  protected readonly addForm = new FormGroup({
    code: new FormControl('', {
      nonNullable: true,
      validators: [
        requiredText(POLICY_MESSAGES.reasonRequired),
        codeShape(REASON_CODE_PATTERN, POLICY_MESSAGES.reasonCodeFormat, normaliseReasonCode),
        notIn(
          () => this.entries().map((entry) => entry.code),
          POLICY_MESSAGES.codeExists,
          'exists',
          normaliseReasonCode,
        ),
      ],
    }),
    internal_description: requiredField(),
    customer_message: requiredField(),
  });

  protected message(control: FormControl<string>): string | null {
    return firstErrorMessage(control.errors);
  }

  protected deleteLabel(entry: ReasonCodeEntry): string {
    return entry.required ? `Delete ${entry.code} (required by the rules engine)` : `Delete ${entry.code}`;
  }

  protected add(directive: FormGroupDirective): void {
    if (this.addForm.invalid) {
      return;
    }
    const value = this.addForm.getRawValue();
    this.added.emit({
      code: normaliseReasonCode(value.code),
      internal_description: value.internal_description.trim(),
      customer_message: value.customer_message.trim(),
    });
    directive.resetForm();
  }
}
