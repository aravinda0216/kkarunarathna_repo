import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { type Observable, ReplaySubject, catchError, of, switchMap, tap } from 'rxjs';
import { AdminApiService } from '../../core/api/admin-api.service';
import type { AuditEntryPage, AuditEntryView } from '../../core/models/admin.models';
import { type AuditAction, ROLE_LABELS } from '../../core/models/enums';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { PagerComponent } from '../../shared/components/pager.component';
import { redactPii } from '../../shared/util/redact-text';

type LoadState = 'loading' | 'ready' | 'failed';

interface AuditQuery {
  readonly action: AuditAction | null;
  readonly offset: number;
}

export const AUDIT_PAGE_SIZE = 50;
const LOAD_FAILED = 'The audit log could not be loaded. Check that the backend is running and try again.';

/** Every AuditAction (api-contracts enum); the record type makes a missing or extra value a compile error. */
const ACTION_FLAGS: Record<AuditAction, true> = {
  POLICY_PUBLISHED: true,
  APPLICATION_SUBMITTED: true,
  DOCUMENT_UPLOADED: true,
  DOCUMENT_VERIFIED: true,
  DOCUMENT_REJECTED: true,
  REUPLOAD_REQUESTED: true,
  APPLICATION_REJECTED: true,
  LOAN_APPROVED: true,
  LOAN_DISBURSED: true,
  REPAYMENT_POSTED: true,
  LOAN_CLOSED: true,
  DECISION_OVERRIDDEN: true,
  BUSINESS_DATE_ADVANCED: true,
  EOD_RUN: true,
  SIGNED_IN: true,
};
export const AUDIT_ACTIONS = Object.keys(ACTION_FLAGS) as AuditAction[];

function isAuditAction(value: string): value is AuditAction {
  return Object.hasOwn(ACTION_FLAGS, value);
}

/** /admin/audit-log: filterable, 50-per-page audit trail with PAN and Aadhaar masked defensively (E10-S5). */
@Component({
  selector: 'tl-audit-log-page',
  imports: [DatePipe, MatButtonModule, MatFormFieldModule, MatInputModule, EmptyStateComponent, ErrorAlertComponent, PagerComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './audit-log.page.html',
  styleUrl: './audit-log.page.scss',
})
export class AuditLogPage {
  private readonly api = inject(AdminApiService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly query$ = new ReplaySubject<AuditQuery>(1);

  protected readonly actions = AUDIT_ACTIONS;
  protected readonly pageSize = AUDIT_PAGE_SIZE;
  protected readonly roleLabels = ROLE_LABELS;
  protected readonly loadFailedMessage = LOAD_FAILED;
  protected readonly redact = redactPii;
  protected readonly query = signal<AuditQuery>({ action: null, offset: 0 });
  protected readonly loadState = signal<LoadState>('loading');
  protected readonly entries = signal<readonly AuditEntryView[]>([]);
  protected readonly total = signal(0);

  constructor() {
    this.query$
      .pipe(
        tap((query) => {
          this.query.set(query);
          this.loadState.set('loading');
        }),
        switchMap((query) => this.fetch(query)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((page) => this.onPage(page));
    this.query$.next(this.query());
  }

  protected setAction(value: string): void {
    this.query$.next({ action: isAuditAction(value) ? value : null, offset: 0 });
  }

  protected goToOffset(offset: number): void {
    this.query$.next({ ...this.query(), offset });
  }

  protected reload(): void {
    this.query$.next(this.query());
  }

  private fetch(query: AuditQuery): Observable<AuditEntryPage | null> {
    return this.api
      .auditLog({ action: query.action ?? undefined, limit: AUDIT_PAGE_SIZE, offset: query.offset })
      .pipe(catchError(() => of(null)));
  }

  private onPage(page: AuditEntryPage | null): void {
    if (page === null) {
      this.loadState.set('failed');
      return;
    }
    this.entries.set(page.items);
    this.total.set(page.total);
    this.loadState.set('ready');
  }
}
