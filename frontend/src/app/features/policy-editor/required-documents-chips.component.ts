import { ChangeDetectionStrategy, Component, type ElementRef, input, viewChild } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { type MatAutocompleteSelectedEvent, MatAutocompleteModule } from '@angular/material/autocomplete';
import { type MatChipInputEvent, MatChipsModule } from '@angular/material/chips';
import { ErrorStateMatcher } from '@angular/material/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import type { RequiredDocument } from '../../core/models/policy.models';
import { ShowOnInvalidErrorStateMatcher, firstErrorMessage } from './policy-validators';

function normalise(text: string): string {
  return text.trim().toLowerCase();
}

/**
 * Required-documents checklist of one product as removable chips, with an autocomplete of the
 * document types from GET /policies/editor-metadata. Keyboard: Enter adds, Delete/Backspace on a
 * focused chip removes it.
 */
@Component({
  selector: 'tl-required-documents-chips',
  imports: [ReactiveFormsModule, MatAutocompleteModule, MatChipsModule, MatFormFieldModule, MatIconModule],
  providers: [{ provide: ErrorStateMatcher, useClass: ShowOnInvalidErrorStateMatcher }],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './required-documents-chips.component.html',
  styleUrl: './required-documents-chips.component.scss',
})
export class RequiredDocumentsChipsComponent {
  readonly control = input.required<FormControl<RequiredDocument[]>>();
  readonly documentTypes = input<readonly RequiredDocument[]>([]);
  readonly inputId = input.required<string>();
  /** Hides the add input and the remove buttons. */
  readonly readOnly = input(false);

  private readonly queryInput = viewChild.required<ElementRef<HTMLInputElement>>('queryInput');
  protected readonly query = new FormControl('', { nonNullable: true });
  private readonly queryText = toSignal(this.query.valueChanges, { initialValue: '' });

  protected errorMessage(): string | null {
    return firstErrorMessage(this.control().errors);
  }

  /** Document types not yet required, filtered by the typed text (label or code). */
  protected available(): readonly RequiredDocument[] {
    const chosen = new Set(this.control().value.map((doc) => doc.document_type));
    const needle = normalise(this.queryText());
    return this.documentTypes().filter(
      (type) =>
        !chosen.has(type.document_type) &&
        (normalise(type.label).includes(needle) || normalise(type.document_type).includes(needle)),
    );
  }

  protected remove(document: RequiredDocument): void {
    const control = this.control();
    control.setValue(control.value.filter((doc) => doc.document_type !== document.document_type));
    control.markAsTouched();
  }

  protected addSelected(event: MatAutocompleteSelectedEvent): void {
    this.add(String(event.option.value));
  }

  /** Enter in the input: add the type whose label or code was typed in full. */
  protected addTyped(event: MatChipInputEvent): void {
    const needle = normalise(event.value);
    const match = this.available().find(
      (type) => normalise(type.label) === needle || normalise(type.document_type) === needle,
    );
    if (match !== undefined) {
      this.add(match.document_type);
    }
  }

  private add(documentType: string): void {
    const control = this.control();
    const document = this.documentTypes().find((type) => type.document_type === documentType);
    if (document !== undefined && !control.value.some((doc) => doc.document_type === documentType)) {
      control.setValue([...control.value, document]);
      control.markAsTouched();
    }
    this.query.setValue('');
    this.queryInput().nativeElement.value = '';
  }
}
