import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ActivatedRoute, Router, type ParamMap } from '@angular/router';
import { type Observable, ReplaySubject, catchError, of, switchMap, tap } from 'rxjs';
import { AdminApiService } from '../../core/api/admin-api.service';
import { CatalogueApiService } from '../../core/api/catalogue-api.service';
import type { ApplicationPage, ApplicationSummary, OverrideResult } from '../../core/models/application.models';
import type { CatalogueProduct } from '../../core/models/catalogue.models';
import { APPLICATION_STATE_LABELS, type ApplicationState } from '../../core/models/enums';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { PagerComponent } from '../../shared/components/pager.component';
import { StatusChipComponent } from '../../shared/components/status-chip.component';
import { InrMoneyPipe } from '../../shared/pipes/inr-money.pipe';
import { StateLabelPipe } from '../../shared/pipes/state-label.pipe';
import { OUTCOME_LABELS, isApplicationState, stateTone } from './applications-format';
import { OverrideDialogComponent, type OverrideDialogData } from './override-dialog.component';

type LoadState = 'loading' | 'ready' | 'failed';

interface Filters {
  readonly status: ApplicationState | null;
  readonly product: string | null;
  readonly offset: number;
}

const PAGE_SIZE = 50;
const LOAD_FAILED = 'The applications could not be loaded. Check that the backend is running and try again.';

function filtersFrom(params: ParamMap): Filters {
  const status = params.get('status');
  return { status: isApplicationState(status) ? status : null, product: params.get('product') || null, offset: 0 };
}

/** /admin: applications table with status and product filters kept in the URL, and the override action (E10-S4). */
@Component({
  selector: 'tl-applications-list-page',
  imports: [
    DatePipe,
    InrMoneyPipe,
    StateLabelPipe,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    EmptyStateComponent,
    ErrorAlertComponent,
    PagerComponent,
    StatusChipComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './applications-list.page.html',
  styleUrl: './applications-list.page.scss',
})
export class ApplicationsListPage {
  private readonly admin = inject(AdminApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  private readonly destroyRef = inject(DestroyRef);
  private readonly request$ = new ReplaySubject<Filters>(1);

  protected readonly pageSize = PAGE_SIZE;
  protected readonly statuses = Object.entries(APPLICATION_STATE_LABELS) as [ApplicationState, string][];
  protected readonly outcomeLabels = OUTCOME_LABELS;
  protected readonly loadFailedMessage = LOAD_FAILED;
  protected readonly stateTone = stateTone;
  protected readonly products = signal<readonly CatalogueProduct[]>([]);
  protected readonly filters = signal<Filters>({ status: null, product: null, offset: 0 });
  protected readonly loadState = signal<LoadState>('loading');
  protected readonly applications = signal<readonly ApplicationSummary[]>([]);
  protected readonly total = signal(0);

  constructor() {
    inject(CatalogueApiService)
      .get()
      .pipe(
        catchError(() => of(null)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((catalogue) => this.products.set(catalogue?.products ?? []));
    this.route.queryParamMap
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((params) => this.request$.next(filtersFrom(params)));
    this.request$
      .pipe(
        tap((filters) => this.start(filters)),
        switchMap((filters) => this.fetch(filters)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((page) => this.onPage(page));
  }

  protected setFilter(key: 'status' | 'product', value: string): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { [key]: value === '' ? null : value },
      queryParamsHandling: 'merge',
    });
  }

  protected clearFilters(): void {
    void this.router.navigate([], { relativeTo: this.route, queryParams: { status: null, product: null }, queryParamsHandling: 'merge' });
  }

  protected goToOffset(offset: number): void {
    this.request$.next({ ...this.filters(), offset });
  }

  protected reload(): void {
    this.request$.next(this.filters());
  }

  protected override(application: ApplicationSummary): void {
    this.dialog
      .open<OverrideDialogComponent, OverrideDialogData, OverrideResult>(OverrideDialogComponent, {
        data: { application },
        width: '560px',
        autoFocus: 'first-tabbable',
      })
      .afterClosed()
      .subscribe((result) => {
        if (result !== undefined) {
          this.applyOverride(result);
        }
      });
  }

  private applyOverride(result: OverrideResult): void {
    this.applications.update((items) =>
      items.map((item) => (item.id === result.id ? { ...item, state: result.state, latest_outcome: 'OVERRIDE' } : item)),
    );
    this.snackBar.open(`Override recorded for ${result.id}. It is now in the underwriter queue.`, 'Dismiss', { duration: 8000 });
  }

  private start(filters: Filters): void {
    this.filters.set(filters);
    this.loadState.set('loading');
  }

  private fetch(filters: Filters): Observable<ApplicationPage | null> {
    return this.admin
      .listApplications({
        status: filters.status === null ? undefined : [filters.status],
        product: filters.product ?? undefined,
        limit: PAGE_SIZE,
        offset: filters.offset,
      })
      .pipe(catchError(() => of(null)));
  }

  private onPage(page: ApplicationPage | null): void {
    if (page === null) {
      this.loadState.set('failed');
      return;
    }
    this.applications.set(page.items);
    this.total.set(page.total);
    this.loadState.set('ready');
  }
}
