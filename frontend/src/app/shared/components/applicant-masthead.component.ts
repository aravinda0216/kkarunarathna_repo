import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** Ledger masthead for the applicant screens: eyebrow, focusable h1, lede and a projected slot. */
@Component({
  selector: 'tl-applicant-masthead',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="masthead">
      <p class="tl-eyebrow eyebrow">{{ eyebrow() }}</p>
      <h1 tabindex="-1" data-focus-target [id]="headingId()">{{ title() }}</h1>
      @if (subtitle(); as text) {
        <p class="lede">{{ text }}</p>
      }
      <ng-content />
    </header>
  `,
  styles: `
    :host {
      display: block;
    }
    .masthead {
      padding: 24px 28px;
      border-radius: var(--tl-radius-lg);
      background: var(--tl-ledger-lines), var(--tl-brand-gradient);
      box-shadow: var(--tl-shadow-2);
      color: var(--tl-on-dark);
    }
    .eyebrow {
      color: var(--tl-accent-on-dark);
    }
    h1 {
      margin: 0;
      overflow-wrap: anywhere;
      font: var(--tl-font-title);
      font-size: 1.75rem;
      letter-spacing: var(--tl-tracking-tight);
    }
    h1:focus-visible {
      outline-color: var(--tl-focus-on-primary);
    }
    .lede {
      max-width: 62ch;
      margin: 8px 0 0;
      color: var(--tl-on-dark-muted);
      font: var(--mat-sys-body-large);
    }
    @media (max-width: 720px) {
      .masthead {
        padding: 20px 16px;
      }
      h1 {
        font-size: 1.5rem;
      }
    }
  `,
})
export class ApplicantMastheadComponent {
  readonly eyebrow = input.required<string>();
  readonly title = input.required<string>();
  readonly subtitle = input<string | null>(null);
  readonly headingId = input<string | null>(null);
}
