import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, forkJoin, map, skip, startWith } from 'rxjs';
import { PolicyApiService } from '../../core/api/policy-api.service';
import type {
  PolicyDocument,
  PolicyValidationError,
  PolicyVersionDetail,
  RequiredDocument,
} from '../../core/models/policy.models';
import { type ProductForm, createProductForm, productErrorCount, toPolicyProduct } from './product-form.factory';

export type LoadState = 'loading' | 'ready' | 'failed';
export type ServerCheckState = 'idle' | 'checking' | 'valid' | 'invalid' | 'failed';

export interface ServerCheck {
  readonly state: ServerCheckState;
  readonly errors: readonly PolicyValidationError[];
}

export interface ProductEntry {
  readonly code: string;
  readonly form: ProductForm;
}

const IDLE: ServerCheck = { state: 'idle', errors: [] };

/**
 * State of the Policy Editor: the active version, one typed form per product, the document-type
 * catalogue (EP-36) and the result of the last server validation (EP-13).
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
  readonly serverCheck = signal<ServerCheck>(IDLE);

  /** Fields showing an error across every product form. */
  readonly errorCount = computed(() => {
    this.revision();
    return this.products().reduce((total, entry) => total + productErrorCount(entry.form), 0);
  });

  readonly canPublish = computed(
    () => this.loadState() === 'ready' && this.errorCount() === 0 && this.serverCheck().state !== 'checking',
  );

  load(): void {
    this.loadState.set('loading');
    forkJoin([this.api.getActive(), this.api.getEditorMetadata()]).subscribe({
      next: ([active, metadata]) => {
        this.active.set(active);
        this.documentTypes.set(metadata.document_types);
        this.products.set(active.document.products.map((product) => this.entryFor(product.code, createProductForm(product))));
        this.serverCheck.set(IDLE);
        this.loadState.set('ready');
      },
      error: () => this.loadState.set('failed'),
    });
  }

  /** Sends the edited document to POST /policies/validate (only when every form is valid). */
  checkWithServer(): void {
    const active = this.active();
    if (active === null || !this.canPublish()) {
      return;
    }
    this.serverCheck.set({ state: 'checking', errors: [] });
    this.api.validate({ document: { ...this.buildDocument(active) } }).subscribe({
      next: (result) => this.serverCheck.set({ state: result.valid ? 'valid' : 'invalid', errors: result.errors }),
      error: () => this.serverCheck.set({ state: 'failed', errors: [] }),
    });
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
        this.serverCheck.set(IDLE);
      });
    return { code, form };
  }
}
