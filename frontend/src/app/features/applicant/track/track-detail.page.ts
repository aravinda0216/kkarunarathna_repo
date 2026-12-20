import { ChangeDetectionStrategy, Component, ElementRef, Injector, afterNextRender, computed, effect, inject, untracked } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { map } from 'rxjs';
import { ApplicantDocumentsComponent } from '../../../shared/components/applicant-documents.component';
import { DecisionPanelComponent } from '../../../shared/components/decision-panel.component';
import { ErrorAlertComponent } from '../../../shared/components/error-alert.component';
import { StatusChipComponent } from '../../../shared/components/status-chip.component';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';
import { StateLabelPipe } from '../../../shared/pipes/state-label.pipe';
import { customerMessagesOf } from '../../../shared/util/decision-messages';
import { stateTone } from '../../../shared/util/state-tone';
import { StatusTimelineComponent } from './status-timeline.component';
import { TrackStore } from './track.store';

/** One application: status timeline, decision in customer language and document re-uploads. */
@Component({
  selector: 'tl-track-detail',
  imports: [
    ApplicantDocumentsComponent,
    DecisionPanelComponent,
    ErrorAlertComponent,
    StatusChipComponent,
    StatusTimelineComponent,
    InrMoneyPipe,
    StateLabelPipe,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './track-detail.page.html',
  styleUrl: './track-detail.page.scss',
})
export class TrackDetailPage {
  protected readonly store = inject(TrackStore);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  private readonly applicationId = toSignal(
    inject(ActivatedRoute).paramMap.pipe(map((params) => params.get('applicationId'))),
    { initialValue: null },
  );

  protected readonly messages = computed(() => {
    const detail = this.store.detail();
    return detail === null ? [] : customerMessagesOf(detail.decision);
  });
  protected readonly tone = stateTone;

  constructor() {
    effect(() => {
      const id = this.applicationId();
      if (id !== null) {
        untracked(() => this.store.select(id));
      }
    });
    effect(() => {
      if (this.store.detailState() === 'ready' && this.store.focusRequested()) {
        untracked(() => this.focusHeading());
      }
    });
  }

  private focusHeading(): void {
    this.store.focusRequested.set(false);
    afterNextRender(
      () => this.host.nativeElement.querySelector<HTMLElement>('[data-detail-heading]')?.focus(),
      { injector: this.injector },
    );
  }
}
