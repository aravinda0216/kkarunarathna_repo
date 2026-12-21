import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { RouterLink } from '@angular/router';
import { UnderwritingApiService } from '../../core/api/underwriting-api.service';
import type { ApplicationSummary } from '../../core/models/application.models';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { PageHeaderComponent } from '../../shared/components/page-header.component';
import { PagerComponent } from '../../shared/components/pager.component';
import { StatusChipComponent } from '../../shared/components/status-chip.component';
import { InrMoneyPipe } from '../../shared/pipes/inr-money.pipe';
import { StateLabelPipe } from '../../shared/pipes/state-label.pipe';
import { stateTone } from '../../shared/util/state-tone';

type LoadState = 'loading' | 'ready' | 'failed';

const QUEUE_PAGE_SIZE = 50;
const LOAD_FAILED = 'The underwriting queue could not be loaded. Check that the backend is running and try again.';

/** /workbench: applications awaiting underwriting, oldest submission first (E7-S5, EP-21). */
@Component({
  selector: 'tl-queue-page',
  imports: [
    InrMoneyPipe,
    StateLabelPipe,
    MatButtonModule,
    RouterLink,
    EmptyStateComponent,
    ErrorAlertComponent,
    PageHeaderComponent,
    PagerComponent,
    StatusChipComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './queue.page.html',
  styleUrl: './queue.page.scss',
})
export class QueuePage {
  private readonly api = inject(UnderwritingApiService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly pageSize = QUEUE_PAGE_SIZE;
  protected readonly loadFailedMessage = LOAD_FAILED;
  protected readonly stateTone = stateTone;
  protected readonly loadState = signal<LoadState>('loading');
  protected readonly applications = signal<readonly ApplicationSummary[]>([]);
  protected readonly total = signal(0);
  protected readonly offset = signal(0);

  constructor() {
    this.load();
  }

  protected goToOffset(offset: number): void {
    this.offset.set(offset);
    this.load();
  }

  protected load(): void {
    this.loadState.set('loading');
    this.api
      .queue({ limit: QUEUE_PAGE_SIZE, offset: this.offset() })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (page) => {
          this.applications.set(page.items);
          this.total.set(page.total);
          this.loadState.set('ready');
        },
        error: () => this.loadState.set('failed'),
      });
  }
}
