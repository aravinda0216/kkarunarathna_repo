import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { AdminApiService } from '../../core/api/admin-api.service';
import type { Bucket } from '../../core/models/enums';
import type { BucketAggregate, PortfolioView } from '../../core/models/operations.models';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { BucketLabelPipe } from '../../shared/pipes/bucket-label.pipe';
import { InrMoneyPipe } from '../../shared/pipes/inr-money.pipe';
import { toPaise } from '../../shared/util/decimal-string';

type LoadState = 'loading' | 'ready' | 'failed';

interface Bar {
  readonly label: string;
  readonly amount: string;
  readonly percent: string;
  readonly bucket: Bucket | null;
}

const BUCKET_ORDER: readonly Bucket[] = ['CURRENT', 'DPD_30', 'DPD_60', 'DPD_90', 'NPA'];
export const BUCKET_RANGES: Record<Bucket, string> = {
  CURRENT: '0 days',
  DPD_30: '1-30 days',
  DPD_60: '31-60 days',
  DPD_90: '61-90 days',
  NPA: 'over 90 days',
};
const LOAD_FAILED = 'The portfolio could not be loaded. Check that the backend is running and try again.';

/** Bar length as a percentage of the largest amount, from integer paise (never floats). */
function percentOf(amount: string, largest: bigint): string {
  const paise = toPaise(amount);
  if (paise === null || largest <= 0n) {
    return '0%';
  }
  const hundredths = (paise * 10000n) / largest;
  return `${Number(hundredths) / 100}%`;
}

function toBars(rows: readonly { label: string; amount: string; bucket: Bucket | null }[]): Bar[] {
  const largest = rows.reduce((max, row) => {
    const paise = toPaise(row.amount) ?? 0n;
    return paise > max ? paise : max;
  }, 0n);
  return rows.map((row) => ({ ...row, percent: percentOf(row.amount, largest) }));
}

/** /admin/portfolio: ACTIVE-loan totals by product and delinquency bucket, each chart with a data table (E10-S5). */
@Component({
  selector: 'tl-portfolio-page',
  imports: [DatePipe, BucketLabelPipe, InrMoneyPipe, MatButtonModule, EmptyStateComponent, ErrorAlertComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './portfolio.page.html',
  styleUrl: './portfolio.page.scss',
})
export class PortfolioPage {
  private readonly api = inject(AdminApiService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly loadState = signal<LoadState>('loading');
  protected readonly portfolio = signal<PortfolioView | null>(null);
  protected readonly ranges = BUCKET_RANGES;
  protected readonly loadFailedMessage = LOAD_FAILED;

  /** Always the five buckets in delinquency order; a bucket the API omits shows zero. */
  protected readonly buckets = computed<BucketAggregate[]>(() => {
    const given = this.portfolio()?.by_bucket ?? [];
    return BUCKET_ORDER.map(
      (bucket) => given.find((row) => row.bucket === bucket) ?? { bucket, loan_count: 0, outstanding_principal: '0.00' },
    );
  });
  protected readonly bucketBars = computed(() =>
    toBars(this.buckets().map((row) => ({ label: row.bucket, amount: row.outstanding_principal, bucket: row.bucket }))),
  );
  protected readonly productBars = computed(() =>
    toBars((this.portfolio()?.by_product ?? []).map((row) => ({ label: row.product_name, amount: row.outstanding_principal, bucket: null }))),
  );

  constructor() {
    this.load();
  }

  protected load(): void {
    this.loadState.set('loading');
    this.api
      .portfolio()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (view) => {
          this.portfolio.set(view);
          this.loadState.set('ready');
        },
        error: () => this.loadState.set('failed'),
      });
  }
}
