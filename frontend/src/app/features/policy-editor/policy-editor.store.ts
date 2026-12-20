import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import type { FormControl, FormGroup } from '@angular/forms';
import { EMPTY, type Observable, catchError, distinctUntilChanged, forkJoin, map, skip, startWith, tap } from 'rxjs';
import { PolicyApiService } from '../../core/api/policy-api.service';
import type {
  PolicyDocument,
  PolicyEditorMetadata,
  PolicyProduct,
  PolicyVersionDetail,
  PolicyVersionSummary,
  RequiredDocument,
} from '../../core/models/policy.models';
import { applyServerErrors, describeError, parsePublishErrors } from './policy-publish-errors';
import { createNewProductEntry } from './new-product-entry';
import { normaliseReasonCode } from './policy-validators';
import {
  type ReasonCodeEntry,
  createReasonCodeEntry,
  reasonCodeErrorCount,
  toReasonCode,
} from './reason-code-form.factory';
import { type ProductForm, createProductForm, productErrorCount, toPolicyProduct } from './product-form.factory';

export type LoadState = 'loading' | 'ready' | 'failed';
export type PublishState = 'idle' | 'publishing' | 'failed';

/** Why the last publish was rejected: field errors went onto the forms, the rest is listed. */
export interface PublishProblem {
  /** Number of validation errors the server reported (0 for a non-validation failure). */
  readonly count: number;
  readonly details: readonly string[];
}

export interface ProductEntry {
  /** The product code: fixed for a loaded product, the trimmed `codeControl` text for a new one. */
  readonly code: string;
  readonly form: ProductForm;
  /** Present only on a product added in this session (E4-S3), whose code is still editable. */
  readonly codeControl?: FormControl<string>;
}

/** Fields showing an error on one product: its form plus, for a new product, its code. */
export function entryErrorCount(entry: ProductEntry): number {
  return productErrorCount(entry.form) + (entry.codeControl?.errors ? 1 : 0);
}

/** The values of a reason code about to be added to the draft policy. */
export interface NewReasonCode {
  readonly code: string;
  readonly internal_description: string;
  readonly customer_message: string;
}

/**
 * State of the Policy Editor: the active version, one typed form per product and per reason code,
 * the document-type catalogue (EP-36) and the outcome of publishing (EP-14), including 422 field
 * errors. Products and reason codes are published together as one document.
 */
@Injectable()
export class PolicyEditorStore {
  private readonly api = inject(PolicyApiService);
  private readonly destroyRef = inject(DestroyRef);
  /** Bumped on every form change so computed signals re-read the (non-signal) forms. */
  private readonly revision = signal(0);

  readonly loadState = signal<LoadState>('loading');
  readonly active = signal<PolicyVersionDetail | null>(null);
  readonly documentTypes = signal<readonly RequiredDocument[]>([]);
  readonly products = signal<readonly ProductEntry[]>([]);
  readonly reasonCodes = signal<readonly ReasonCodeEntry[]>([]);
  /** The product added last, so its panel opens and takes focus. */
  readonly addedProduct = signal<ProductEntry | null>(null);
  readonly publishState = signal<PublishState>('idle');
  readonly publishProblem = signal<PublishProblem | null>(null);
  /** Products whose panels must be open because the server rejected one of their fields. */
  readonly openCodes = signal<readonly string[]>([]);
  readonly nextVersion = computed(() => (this.active()?.version ?? 0) + 1);

  /** Fields showing an error across every product form. */
  readonly errorCount = computed(() => {
    this.revision();
    const products = this.products().reduce((total, entry) => total + entryErrorCount(entry), 0);
    return this.reasonCodes().reduce((total, entry) => total + reasonCodeErrorCount(entry.form), products);
  });

  readonly canPublish = computed(
    () => this.loadState() === 'ready' && this.errorCount() === 0 && this.publishState() !== 'publishing',
  );

  /** Loads the active policy; `quiet` keeps the editor on screen (used after a publish). */
  load(quiet = false): void {
    if (!quiet) {
      this.loadState.set('loading');
    }
    forkJoin([this.api.getActive(), this.api.getEditorMetadata()]).subscribe({
      next: ([active, metadata]) => {
        this.active.set(active);
        this.documentTypes.set(metadata.document_types);
        this.products.set(active.document.products.map((product) => this.loadedProduct(product)));
        this.reasonCodes.set(this.loadedReasonCodes(active, metadata));
        this.addedProduct.set(null);
        this.resetPublish();
        this.loadState.set('ready');
      },
      error: () => this.loadState.set('failed'),
    });
  }

  /** Opens an empty product at the end of the list; its code is checked against every other product. */
  addProduct(): void {
    const entry = createNewProductEntry((self) =>
      this.products()
        .filter((other) => other.codeControl !== self)
        .map((other) => other.code),
    );
    this.watch(entry.form);
    this.watchCode(entry);
    this.products.update((entries) => [...entries, entry]);
    this.addedProduct.set(entry);
  }

  /** Appends a reason code; false (nothing added) when the code is already in the draft. */
  addReasonCode(value: NewReasonCode): boolean {
    const code = normaliseReasonCode(value.code);
    if (this.reasonCodes().some((entry) => entry.code === code)) {
      return false;
    }
    const entry = createReasonCodeEntry({ ...value, code }, false);
    this.watch(entry.form);
    this.reasonCodes.update((entries) => [...entries, entry]);
    return true;
  }

  /** Removes a reason code from the draft; false for an unknown code or one the engine requires. */
  removeReasonCode(code: string): boolean {
    const target = this.reasonCodes().find((entry) => entry.code === code);
    if (target === undefined || target.required) {
      return false;
    }
    this.reasonCodes.update((entries) => entries.filter((entry) => entry !== target));
    return true;
  }

  /** POSTs the edited document with the change note (EP-14); a 422 is mapped onto the forms. */
  publish(changeNote: string): Observable<PolicyVersionSummary> {
    const active = this.active();
    if (active === null || !this.canPublish()) {
      return EMPTY;
    }
    this.publishState.set('publishing');
    this.publishProblem.set(null);
    return this.api.publish({ document: this.buildDocument(active), change_note: changeNote }).pipe(
      tap(() => this.load(true)),
      catchError((error: unknown) => {
        this.fail(error);
        return EMPTY;
      }),
    );
  }

  private fail(error: unknown): void {
    this.publishState.set('failed');
    const errors = parsePublishErrors(error);
    if (errors === null) {
      this.publishProblem.set({ count: 0, details: [] });
      return;
    }
    const applied = applyServerErrors(this.products(), errors);
    this.openCodes.set(applied.codes);
    this.publishProblem.set({ count: errors.length, details: applied.unmatched.map(describeError) });
  }

  private resetPublish(): void {
    this.publishState.set('idle');
    this.publishProblem.set(null);
    this.openCodes.set([]);
  }

  private buildDocument(active: PolicyVersionDetail): PolicyDocument {
    const products = this.products().map((entry) => toPolicyProduct(entry.code, entry.form));
    return { ...active.document, products, reason_codes: this.reasonCodes().map(toReasonCode) };
  }

  private loadedProduct(product: PolicyProduct): ProductEntry {
    const form = createProductForm(product);
    this.watch(form);
    return { code: product.code, form };
  }

  private loadedReasonCodes(active: PolicyVersionDetail, metadata: PolicyEditorMetadata): readonly ReasonCodeEntry[] {
    const required = new Set(metadata.required_reason_codes);
    return active.document.reason_codes.map((reasonCode) => {
      const entry = createReasonCodeEntry(reasonCode, required.has(reasonCode.code));
      this.watch(entry.form);
      return entry;
    });
  }

  /** A new product's code lives outside its form: re-check the other new codes, then recount. */
  private watchCode(entry: ProductEntry): void {
    entry.codeControl?.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      for (const other of this.products()) {
        if (other.codeControl !== undefined && other !== entry) {
          other.codeControl.updateValueAndValidity({ emitEvent: false });
        }
      }
      this.revision.update((value) => value + 1);
    });
  }

  /** Recounts errors whenever the form's status or (really changed) value moves. */
  private watch(form: FormGroup): void {
    const bump = (): void => this.revision.update((value) => value + 1);
    form.statusChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(bump);
    // Controls may re-emit an unchanged value (e.g. the chip grid on blur); only real edits
    // invalidate the last server check.
    const snapshot = (): string => JSON.stringify(form.getRawValue());
    form.valueChanges
      .pipe(
        map(snapshot),
        startWith(snapshot()),
        distinctUntilChanged(),
        skip(1),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(bump);
  }
}
