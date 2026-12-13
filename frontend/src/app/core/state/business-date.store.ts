import { Injectable, inject, signal } from '@angular/core';
import { BusinessDateApiService } from '../api/business-date-api.service';

/** App-wide holder of the current business date shown in the toolbar. */
@Injectable({ providedIn: 'root' })
export class BusinessDateStore {
  private readonly api = inject(BusinessDateApiService);
  private readonly dateSignal = signal<string | null>(null);
  private readonly failedSignal = signal(false);

  /** ISO date (YYYY-MM-DD), or null before the first successful load. */
  readonly businessDate = this.dateSignal.asReadonly();
  readonly loadFailed = this.failedSignal.asReadonly();

  load(): void {
    this.api.get().subscribe({
      next: (view) => {
        this.dateSignal.set(view.business_date);
        this.failedSignal.set(false);
      },
      error: () => {
        this.failedSignal.set(true);
      },
    });
  }

  clear(): void {
    this.dateSignal.set(null);
    this.failedSignal.set(false);
  }
}
