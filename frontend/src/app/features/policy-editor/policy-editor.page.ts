import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatIconModule } from '@angular/material/icon';
import type { PolicyVersionDetail } from '../../core/models/policy.models';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { PolicyEditorStore } from './policy-editor.store';
import { ProductPanelComponent } from './product-panel.component';

const LOAD_FAILED = 'The active policy could not be loaded. Check that the backend is running and try again.';
const CHECK_FAILED = 'The validation service did not respond. Your edits are kept; try again.';

/**
 * /policy: the active policy version and one validated form per product (E4-S2). Publish is
 * enabled only while every product passes the BR-19 checks; until the publish dialog exists it
 * runs the server-side validation (POST /policies/validate) and shows the result inline.
 */
@Component({
  selector: 'tl-policy-editor-page',
  imports: [DatePipe, MatButtonModule, MatExpansionModule, MatIconModule, ErrorAlertComponent, ProductPanelComponent],
  providers: [PolicyEditorStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './policy-editor.page.html',
  styleUrl: './policy-editor.page.scss',
})
export class PolicyEditorPage {
  protected readonly store = inject(PolicyEditorStore);
  protected readonly loadFailedMessage = LOAD_FAILED;
  protected readonly checkFailedMessage = CHECK_FAILED;

  constructor() {
    this.store.load();
  }

  protected publisher(active: PolicyVersionDetail): string {
    if (active.published_by_name !== null) {
      return active.published_by_name;
    }
    return active.source === 'SEED' ? 'System (seed)' : active.published_by;
  }

  protected serverErrors(): string[] {
    return this.store
      .serverCheck()
      .errors.map((error) => `${error.product_code ?? 'Policy'} · ${error.field}: ${error.message}`);
  }
}
