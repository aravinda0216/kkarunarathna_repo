import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatIconModule } from '@angular/material/icon';
import { RouterLink } from '@angular/router';
import { PolicyApiService } from '../../core/api/policy-api.service';
import { ApiError } from '../../core/http/api-error';
import type { PolicyVersionDetail } from '../../core/models/policy.models';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { publisherName, statusLabel } from './policy-format';
import type { ProductEntry } from './policy-editor.store';
import { PolicyTabsComponent } from './policy-tabs.component';
import { createProductForm } from './product-form.factory';
import { ProductPanelComponent } from './product-panel.component';

type ViewState = 'loading' | 'ready' | 'missing' | 'failed';

const MISSING = 'That policy version does not exist. Open the history to pick one.';
const FAILED = 'The version could not be loaded. Check that the backend is running and try again.';

/**
 * /policy/versions/:version: one published version shown read-only (E4-S4 AC4). There is no
 * Publish button here; a version can only be superseded by publishing from the editor.
 */
@Component({
  selector: 'tl-policy-version-view-page',
  imports: [
    DatePipe,
    RouterLink,
    MatButtonModule,
    MatExpansionModule,
    MatIconModule,
    ErrorAlertComponent,
    PolicyTabsComponent,
    ProductPanelComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './policy-version-view.page.html',
  styleUrl: './policy-version-view.page.scss',
})
export class PolicyVersionViewPage {
  private readonly api = inject(PolicyApiService);

  /** Route parameter `:version` (bound by withComponentInputBinding). */
  readonly version = input.required<string>();

  protected readonly missingMessage = MISSING;
  protected readonly failedMessage = FAILED;
  protected readonly publisher = publisherName;
  protected readonly label = statusLabel;

  protected readonly state = signal<ViewState>('loading');
  protected readonly detail = signal<PolicyVersionDetail | null>(null);
  protected readonly entries = computed<readonly ProductEntry[]>(
    () => this.detail()?.document.products.map((product) => ({ code: product.code, form: createProductForm(product) })) ?? [],
  );

  constructor() {
    // Reloads when the route is reused for another version.
    effect(() => {
      this.version();
      untracked(() => this.load());
    });
  }

  protected load(): void {
    const number = Number(this.version());
    if (!Number.isInteger(number) || number < 1) {
      this.state.set('missing');
      return;
    }
    this.state.set('loading');
    this.api.getVersion(number).subscribe({
      next: (detail) => {
        this.detail.set(detail);
        this.state.set('ready');
      },
      error: (error: unknown) => this.state.set(error instanceof ApiError && error.status === 404 ? 'missing' : 'failed'),
    });
  }
}
