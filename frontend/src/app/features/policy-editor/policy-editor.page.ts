import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatExpansionModule } from '@angular/material/expansion';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';
import { MatSnackBar } from '@angular/material/snack-bar';
import { filter, switchMap } from 'rxjs';
import { ErrorAlertComponent } from '../../shared/components/error-alert.component';
import { PolicyEditorStore, type PublishProblem } from './policy-editor.store';
import { publisherName } from './policy-format';
import { PolicyTabsComponent } from './policy-tabs.component';
import { PublishDialogComponent, type PublishDialogData } from './publish-dialog.component';
import { ProductPanelComponent } from './product-panel.component';

const LOAD_FAILED = 'The active policy could not be loaded. Check that the backend is running and try again.';
const PUBLISH_FAILED = 'The server could not publish this policy. Nothing was published and your edits are kept; try again.';
const FIELDS_REJECTED = 'Nothing was published. The affected fields are highlighted below.';

/**
 * /policy: the active policy version and one validated form per product (E4-S2). Publish is
 * enabled only while every product passes the BR-19 checks; it opens a dialog asking for the
 * change note and then publishes (E4-S4). Server 422 errors appear next to the matching field.
 */
@Component({
  selector: 'tl-policy-editor-page',
  imports: [DatePipe, MatButtonModule, MatExpansionModule, MatIconModule, ErrorAlertComponent, PolicyTabsComponent, ProductPanelComponent],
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

  constructor() {
    this.store.load();
  }

  protected readonly publisher = publisherName;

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
