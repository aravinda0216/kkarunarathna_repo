import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { ErrorStateMatcher } from '@angular/material/core';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatIconModule } from '@angular/material/icon';
import { MatInputModule } from '@angular/material/input';
import type { RequiredDocument } from '../../core/models/policy.models';
import { InrMoneyPipe } from '../../shared/pipes/inr-money.pipe';
import { type ProductEntry, entryErrorCount } from './policy-editor.store';
import { SCORE_MAX, SCORE_MIN, ShowOnInvalidErrorStateMatcher, firstErrorMessage } from './policy-validators';
import {
  FIELD_SECTIONS,
  type FieldKind,
  type FieldSpec,
  type ProductField,
  scoreBand,
} from './product-form.factory';
import { RequiredDocumentsChipsComponent } from './required-documents-chips.component';

const INPUT_MODES: Record<FieldKind, string> = { text: 'text', money: 'decimal', rate: 'decimal', integer: 'numeric' };

export interface BandZone {
  readonly kind: 'reject' | 'review' | 'approve';
  readonly span: number;
}

/** One product of the active policy as an expansion panel of typed, validated fields. */
@Component({
  selector: 'tl-product-panel',
  imports: [
    ReactiveFormsModule,
    MatExpansionModule,
    MatFormFieldModule,
    MatIconModule,
    MatInputModule,
    InrMoneyPipe,
    RequiredDocumentsChipsComponent,
  ],
  providers: [{ provide: ErrorStateMatcher, useClass: ShowOnInvalidErrorStateMatcher }],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './product-panel.component.html',
  styleUrl: './product-panel.component.scss',
})
export class ProductPanelComponent {
  readonly entry = input.required<ProductEntry>();
  readonly documentTypes = input<readonly RequiredDocument[]>([]);
  readonly expanded = input(false);
  /** Shows the values without letting them be edited (a published version, E4-S4). */
  readonly readOnly = input(false);

  protected readonly sections = FIELD_SECTIONS;
  protected readonly scoreMin = SCORE_MIN;
  protected readonly scoreMax = SCORE_MAX;
  private readonly money = new InrMoneyPipe();

  private static nextId = 0;
  /** Ids of a new product cannot use its (still editable, maybe empty) code. */
  private readonly uid = ProductPanelComponent.nextId++;

  protected fieldId(key: string): string {
    const entry = this.entry();
    return entry.codeControl === undefined ? `${entry.code.toLowerCase()}-${key}` : `new-product-${this.uid}-${key}`;
  }

  protected codeMessage(): string | null {
    return firstErrorMessage(this.entry().codeControl?.errors ?? null);
  }

  protected inputMode(kind: FieldKind): string {
    return INPUT_MODES[kind];
  }

  protected message(key: ProductField): string | null {
    return firstErrorMessage(this.entry().form.controls[key].errors);
  }

  /** Money fields echo their value in rupees; other fields show their static hint. */
  protected hint(field: FieldSpec): string | null {
    if (field.kind !== 'money') {
      return field.hint ?? null;
    }
    const shown = this.money.transform(this.entry().form.controls[field.key].value);
    return shown === '' ? null : `Shown as ${shown}`;
  }

  protected errorCount(): number {
    return entryErrorCount(this.entry());
  }

  /** Valid, ordered cut-offs, or null while either is in error. */
  protected cutoffs(): { reject: number; approve: number } | null {
    return scoreBand(this.entry().form);
  }

  /** Reject / review / approve spans of the 300-900 scale. */
  protected zones(cutoffs: { reject: number; approve: number }): readonly BandZone[] {
    return [
      { kind: 'reject', span: cutoffs.reject - SCORE_MIN },
      { kind: 'review', span: cutoffs.approve - cutoffs.reject },
      { kind: 'approve', span: SCORE_MAX - cutoffs.approve },
    ];
  }
}
