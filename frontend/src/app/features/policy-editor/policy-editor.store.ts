import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { EMPTY, type Observable, catchError, distinctUntilChanged, forkJoin, map, skip, startWith, tap } from 'rxjs';
import { PolicyApiService } from '../../core/api/policy-api.service';
import type {
  PolicyDocument,
  PolicyVersionDetail,
  PolicyVersionSummary,
  RequiredDocument,
} from '../../core/models/policy.models';
import { applyServerErrors, describeError, parsePublishErrors } from './policy-publish-errors';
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
  readonly code: string;
  readonly form: ProductForm;
}

/**
 * State of the Policy Editor: the active version, one typed form per product, the document-type
 * catalogue (EP-36) and the outcome of publishing (EP-14), including 422 field errors.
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
  readonly publishState = signal<PublishState>('idle');
  readonly publishProblem = signal<PublishProblem | null>(null);
  /** Products whose panels must be open because the server rejected one of their fields. */
  readonly openCodes = signal<readonly string[]>([]);
  readonly nextVersion = computed(() => (this.active()?.version ?? 0) + 1);

  /** Fields showing an error across every product form. */
  readonly errorCount = computed(() => {
    this.revision();
    return this.products().reduce((total, entry) => total + productErrorCount(entry.form), 0);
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
        this.products.set(active.document.products.map((product) => this.entryFor(product.code, createProductForm(product))));
        this.resetPublish();
        this.loadState.set('ready');
      },
      error: () => this.loadState.set('failed'),
    });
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
    return { ...active.document, products };
  }

  private entryFor(code: string, form: ProductForm): ProductEntry {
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
      .subscribe(() => {
        bump();
      });
    return { code, form };
  }
}
