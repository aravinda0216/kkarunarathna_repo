import { ChangeDetectionStrategy, Component, inject, output, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { OperationsApiService } from '../../core/api/operations-api.service';
import { ApiError } from '../../core/http/api-error';
import { BUCKET_LABELS, type Bucket } from '../../core/models/enums';
import type { EodResult } from '../../core/models/operations.models';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { BucketLabelPipe } from '../../shared/pipes/bucket-label.pipe';
import { formatDate } from '../../shared/util/date-format';

const BUCKET_ORDER = Object.keys(BUCKET_LABELS) as Bucket[];

/** "Run end-of-day" (EP-08) and its job summary: loans processed, bucket changes, count per bucket. */
@Component({
  selector: 'tl-eod-panel',
  imports: [MatButtonModule, BucketLabelPipe, ErrorAlertComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './eod-panel.component.html',
  styleUrl: './eod-panel.component.scss',
})
export class EodPanelComponent {
  private readonly api = inject(OperationsApiService);

  /** Emits the finished run so the page can refresh what it changed (dates, loan buckets). */
  readonly completed = output<EodResult>();

  protected readonly buckets = BUCKET_ORDER;
  protected readonly formatDate = formatDate;
  protected readonly running = signal(false);
  protected readonly result = signal<EodResult | null>(null);
  protected readonly errorMessage = signal<string | null>(null);

  protected run(): void {
    this.running.set(true);
    this.errorMessage.set(null);
    this.api.runEndOfDay().subscribe({
      next: (result) => {
        this.result.set(result);
        this.running.set(false);
        this.completed.emit(result);
      },
      error: (error: unknown) => {
        this.running.set(false);
        this.errorMessage.set(error instanceof ApiError ? error.message : 'End-of-day could not be run. Try again.');
      },
    });
  }
}
