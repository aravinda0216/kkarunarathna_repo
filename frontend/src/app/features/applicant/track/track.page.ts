import { ChangeDetectionStrategy, Component, OnInit, effect, inject, untracked } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { Router, RouterLink, RouterOutlet } from '@angular/router';
import { ApplicantMastheadComponent } from '../../../shared/components/applicant-masthead.component';
import { EmptyStateComponent } from '../../../shared/components/empty-state.component';
import { ErrorAlertComponent } from '../../../shared/components/error-alert.component';
import { StatusChipComponent } from '../../../shared/components/status-chip.component';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';
import { StateLabelPipe } from '../../../shared/pipes/state-label.pipe';
import { formatDate } from '../../../shared/util/date-format';
import { stateTone } from '../../../shared/util/state-tone';
import { TrackStore } from './track.store';

/** Applicant Track screen: the list of applications beside the selected application's detail. */
@Component({
  selector: 'tl-track-page',
  imports: [
    MatButtonModule,
    RouterLink,
    RouterOutlet,
    ApplicantMastheadComponent,
    EmptyStateComponent,
    ErrorAlertComponent,
    StatusChipComponent,
    InrMoneyPipe,
    StateLabelPipe,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './track.page.html',
  styleUrl: './track.page.scss',
})
export class TrackPage implements OnInit {
  protected readonly store = inject(TrackStore);
  private readonly router = inject(Router);

  protected readonly tone = stateTone;
  protected readonly date = formatDate;

  constructor() {
    // Land on the newest application when no application is named in the URL.
    effect(() => {
      const first = this.store.items()[0];
      if (first !== undefined && this.store.listState() === 'ready') {
        untracked(() => this.openFirstIfNone(first.id));
      }
    });
  }

  ngOnInit(): void {
    this.store.loadList();
  }

  protected open(id: string): void {
    this.store.focusRequested.set(true);
    void this.router.navigate(['/track', id]);
  }

  private openFirstIfNone(id: string): void {
    if (this.store.selectedId() === null && !this.router.url.split('?')[0]?.match(/\/track\/[^/]+/)) {
      void this.router.navigate(['/track', id], { replaceUrl: true });
    }
  }
}
