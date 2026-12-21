import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import type { TimelineEntry } from '../../../core/models/application.models';
import type { ApplicationState } from '../../../core/models/enums';
import { StateLabelPipe } from '../../../shared/pipes/state-label.pipe';
import { formatDateTime } from '../../../shared/util/date-format';

/** States an application normally moves through after document review. */
const ONWARD_PATH: readonly ApplicationState[] = ['DOCS_VERIFIED', 'APPROVED', 'DISBURSED', 'ACTIVE'];
const TERMINAL: readonly ApplicationState[] = ['AUTO_REJECTED', 'REJECTED', 'CLOSED'];

interface TimelineStep {
  state: ApplicationState;
  kind: 'done' | 'current' | 'todo';
  when: string;
  at: string | null;
}

/** Vertical status timeline: states passed through (with times) then the steps still ahead. */
@Component({
  selector: 'tl-status-timeline',
  imports: [StateLabelPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ol class="timeline" aria-label="Application status timeline">
      @for (step of steps(); track $index) {
        <li [class]="step.kind" [attr.aria-current]="step.kind === 'current' ? 'step' : null">
          <span class="dot" aria-hidden="true">{{ step.kind === 'done' ? '&#10003;' : $index + 1 }}</span>
          <div class="body">
            <span class="label">{{ step.state | stateLabel }}</span>
            @if (step.kind === 'current') {
              <span class="sr-only"> (current)</span>
            } @else if (step.kind === 'todo') {
              <span class="sr-only"> (not yet reached)</span>
            }
            @if (step.at) {
              <time class="when tl-num" [attr.datetime]="step.at">{{ step.when }}</time>
            } @else {
              <span class="when">Not yet reached</span>
            }
          </div>
        </li>
      }
    </ol>
  `,
  styleUrl: './status-timeline.component.scss',
})
export class StatusTimelineComponent {
  readonly entries = input.required<readonly TimelineEntry[]>();

  protected readonly steps = computed<TimelineStep[]>(() => {
    const passed = this.entries();
    const done: TimelineStep[] = passed.map((entry, index) => ({
      state: entry.to_state,
      kind: index === passed.length - 1 ? 'current' : 'done',
      when: formatDateTime(entry.changed_at),
      at: entry.changed_at,
    }));
    const ahead: TimelineStep[] = this.upcoming(passed).map((state) => ({
      state,
      kind: 'todo',
      when: '',
      at: null,
    }));
    return [...done, ...ahead];
  });

  private upcoming(passed: readonly TimelineEntry[]): readonly ApplicationState[] {
    const last = passed.at(-1)?.to_state;
    if (last === undefined || TERMINAL.includes(last)) {
      return [];
    }
    const furthest = Math.max(-1, ...passed.map((entry) => ONWARD_PATH.indexOf(entry.to_state)));
    return ONWARD_PATH.slice(furthest + 1);
  }
}
