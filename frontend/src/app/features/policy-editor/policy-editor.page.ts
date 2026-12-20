import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, ElementRef, Injector, afterNextRender, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar } from '@angular/material/snack-bar';
import { ActivatedRoute } from '@angular/router';
import { filter, map, switchMap } from 'rxjs';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { PolicyEditorStore, type PublishProblem } from './policy-editor.store';
import { publisherName } from './policy-format';
import { PolicyTabsComponent } from './policy-tabs.component';
import { PublishDialogComponent, type PublishDialogData } from './publish-dialog.component';
import { ProductPanelComponent } from './product-panel.component';
import { ReasonCodesTableComponent } from './reason-codes-table.component';

const LOAD_FAILED = 'The active policy could not be loaded. Check that the backend is running and try again.';
const PUBLISH_FAILED = 'The server could not publish this policy. Nothing was published and your edits are kept; try again.';
const FIELDS_REJECTED = 'Nothing was published. The affected fields are highlighted below.';

/**
 * /policy: the active policy version, one validated form per product (E4-S2) and the reason-code
 * table (E4-S3). Publish is
 * enabled only while every product passes the BR-19 checks; it opens a dialog asking for the
 * change note and then publishes (E4-S4). Server 422 errors appear next to the matching field.
 */
@Component({
  selector: 'tl-policy-editor-page',
  imports: [DatePipe, MatButtonModule, MatExpansionModule, MatIconModule, ErrorAlertComponent, PolicyTabsComponent, ProductPanelComponent, ReasonCodesTableComponent],
  providers: [PolicyEditorStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './policy-editor.page.html',
  styleUrl: './policy-editor.page.scss',
})
export class PolicyEditorPage {
  protected readonly store = inject(PolicyEditorStore);
  protected readonly loadFailedMessage = LOAD_FAILED;
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  /** Products (default) or Reason codes: one page and one draft, so one Publish covers both. */
  protected readonly tab = toSignal(
    inject(ActivatedRoute).queryParamMap.pipe(map((params) => (params.get('tab') === 'reason-codes' ? 'reason-codes' : 'products'))),
    { initialValue: 'products' },
  );

  constructor() {
    this.store.load();
  }

  protected readonly publisher = publisherName;

  /** Opens an empty product and moves focus to its code field. */
  protected addProduct(): void {
    this.store.addProduct();
    afterNextRender(() => this.host.nativeElement.querySelector<HTMLInputElement>('.new-product-code input')?.focus(), {
      injector: this.injector,
    });
  }

  protected problemTitle(problem: PublishProblem): string {
    if (problem.count === 0) {
      return 'Publish failed';
    }
    const noun = problem.count === 1 ? 'error' : 'errors';
    return `Publish failed: the server found ${problem.count} validation ${noun}`;
  }

  protected problemMessage(problem: PublishProblem): string {
    return problem.count === 0 ? PUBLISH_FAILED : FIELDS_REJECTED;
  }

  /** Asks for the change note, then publishes and confirms with the new version number. */
  protected openPublish(): void {
    this.dialog
      .open<PublishDialogComponent, PublishDialogData, string | undefined>(PublishDialogComponent, {
        data: { nextVersion: this.store.nextVersion() },
        width: '520px',
        maxWidth: 'calc(100vw - 24px)',
      })
      .afterClosed()
      .pipe(
        filter((note): note is string => note !== undefined),
        switchMap((note) => this.store.publish(note)),
      )
      .subscribe((summary) => this.snackBar.open(`Published version ${summary.version}`, 'Dismiss', { duration: 6000 }));
  }
}
