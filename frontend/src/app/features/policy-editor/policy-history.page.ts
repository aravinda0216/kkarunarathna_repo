import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatTableModule } from '@angular/material/table';
import { RouterLink } from '@angular/router';
import { PolicyApiService } from '../../core/api/policy-api.service';
import type { PolicyVersionSummary } from '../../core/models/policy.models';
import { EmptyStateComponent } from '../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { StatusChipComponent } from '../../shared/components/status-chip.component';
import { publisherName, statusLabel } from './policy-format';
import { PolicyTabsComponent } from './policy-tabs.component';

const PAGE_SIZE = 100;
const FAILED = 'The version history could not be loaded. Check that the backend is running and try again.';

/** /policy/history: every policy version, newest first (E4-S4 AC3). */
@Component({
  selector: 'tl-policy-history-page',
  imports: [
    DatePipe,
    RouterLink,
    MatButtonModule,
    MatTableModule,
    EmptyStateComponent,
    ErrorAlertComponent,
    PolicyTabsComponent,
    StatusChipComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './policy-history.page.html',
  styleUrl: './policy-history.page.scss',
})
export class PolicyHistoryPage {
  private readonly api = inject(PolicyApiService);

  protected readonly columns = ['version', 'status', 'publishedBy', 'publishedAt', 'changeNote', 'actions'];
  protected readonly failedMessage = FAILED;
  protected readonly publisher = publisherName;
  protected readonly label = statusLabel;

  protected readonly state = signal<'loading' | 'ready' | 'failed'>('loading');
  protected readonly versions = signal<readonly PolicyVersionSummary[]>([]);
  protected readonly total = signal(0);
  protected readonly activeVersion = computed(() => this.versions().find((v) => v.status === 'ACTIVE')?.version ?? '');

  constructor() {
    this.load();
  }

  protected load(): void {
    this.state.set('loading');
    this.api.list({ limit: PAGE_SIZE }).subscribe({
      next: (page) => {
        this.versions.set([...page.items].sort((a, b) => b.version - a.version));
        this.total.set(page.total);
        this.state.set('ready');
      },
      error: () => this.state.set('failed'),
    });
  }
}
