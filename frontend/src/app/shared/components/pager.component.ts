import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';

/** Previous/next pager with a "from-to of total" range; emits the new zero-based offset. */
@Component({
  selector: 'tl-pager',
  imports: [MatIconModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <nav class="pager" [attr.aria-label]="label()">
      <span class="range tl-num" role="status" aria-live="polite">{{ range() }}</span>
      <button type="button" class="step" aria-label="Previous page" [disabled]="!hasPrevious()" (click)="go(-1)">
        <mat-icon aria-hidden="true">chevron_left</mat-icon>
      </button>
      <button type="button" class="step" aria-label="Next page" [disabled]="!hasNext()" (click)="go(1)">
        <mat-icon aria-hidden="true">chevron_right</mat-icon>
      </button>
    </nav>
  `,
  styles: `
    .pager {
      display: flex;
      align-items: center;
      justify-content: flex-end;
      gap: 4px;
      padding: 8px 12px;
      border-top: 1px solid var(--mat-sys-outline-variant);
      color: var(--mat-sys-on-surface-variant);
      font: var(--mat-sys-body-small);
    }
    .range {
      margin-right: 8px;
    }
    .step {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 36px;
      height: 36px;
      border: 0;
      border-radius: 50%;
      background: transparent;
      color: var(--tl-ink);
      cursor: pointer;
    }
    .step:hover:not(:disabled) {
      background: var(--tl-accent-soft);
    }
    .step:disabled {
      color: var(--mat-sys-outline);
      cursor: not-allowed;
    }
  `,
})
export class PagerComponent {
  readonly total = input.required<number>();
  readonly limit = input.required<number>();
  readonly offset = input(0);
  readonly label = input('Pages');
  readonly offsetChange = output<number>();

  protected readonly hasPrevious = computed(() => this.offset() > 0);
  protected readonly hasNext = computed(() => this.offset() + this.limit() < this.total());
  protected readonly range = computed(() => {
    const total = this.total();
    if (total === 0) {
      return '0 of 0';
    }
    const to = Math.min(this.offset() + this.limit(), total);
    return `${this.offset() + 1}–${to} of ${total}`;
  });

  protected go(direction: -1 | 1): void {
    this.offsetChange.emit(Math.max(0, this.offset() + direction * this.limit()));
  }
}
