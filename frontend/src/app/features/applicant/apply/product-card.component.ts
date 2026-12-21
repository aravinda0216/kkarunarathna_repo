import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import type { CatalogueProduct } from '../../../core/models/catalogue.models';
import { InrMoneyPipe } from '../../../shared/pipes/inr-money.pipe';

/** One catalogue product: rate, amount and tenure range, minimum income and an Apply action. */
@Component({
  selector: 'tl-product-card',
  imports: [MatButtonModule, InrMoneyPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article class="product-card" [attr.aria-labelledby]="'product-' + product().product_code">
      <p class="tl-eyebrow code">{{ product().product_code }}</p>
      <h2 [id]="'product-' + product().product_code">{{ product().product_name }}</h2>
      <p class="rate">
        <span class="rate-value tl-num">{{ product().annual_rate }}%</span>
        <span class="rate-note">p.a. reducing balance</span>
      </p>
      <dl class="terms">
        <dt>Amount</dt>
        <dd class="tl-num">{{ product().min_amount | inrMoney }} - {{ product().max_amount | inrMoney }}</dd>
        <dt>Tenure</dt>
        <dd class="tl-num">{{ product().min_tenure_months }} - {{ product().max_tenure_months }} months</dd>
        <dt>Min. income</dt>
        <dd class="tl-num">{{ product().min_monthly_income | inrMoney }} / month</dd>
        <dt>Documents</dt>
        <dd>{{ product().required_documents.length }} required</dd>
      </dl>
      <button
        mat-flat-button
        type="button"
        class="apply"
        [attr.aria-label]="'Apply for ' + product().product_name"
        (click)="selected.emit(product())"
      >
        Apply
      </button>
    </article>
  `,
  styles: `
    :host {
      display: block;
    }
    .product-card {
      display: flex;
      flex-direction: column;
      height: 100%;
      box-sizing: border-box;
      padding: 20px 22px 22px;
      border-top: var(--tl-rule) solid var(--tl-navy);
      border-radius: var(--tl-radius-lg);
      background: var(--mat-sys-surface);
      box-shadow: var(--tl-shadow-1);
      transition: box-shadow 120ms ease;
    }
    .product-card:hover {
      box-shadow: var(--tl-shadow-2);
    }
    .code {
      margin-bottom: 2px;
    }
    h2 {
      margin: 0;
      color: var(--tl-ink);
      font: var(--tl-font-section);
      font-size: 1.3rem;
      letter-spacing: var(--tl-tracking-tight);
    }
    .rate {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 6px 8px;
      margin: 10px 0 14px;
    }
    .rate-value {
      color: var(--tl-accent);
      font: var(--tl-font-display);
      font-size: 2.25rem;
      letter-spacing: var(--tl-tracking-tight);
    }
    .rate-note {
      color: var(--mat-sys-on-surface-variant);
      font-size: 0.8125rem;
    }
    .terms {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      gap: 8px 16px;
      flex: 1 1 auto;
      margin: 0 0 18px;
      padding-top: 12px;
      border-top: 1px solid var(--mat-sys-outline-variant);
    }
    dt {
      color: var(--mat-sys-on-surface-variant);
      font: var(--tl-font-eyebrow);
      letter-spacing: var(--tl-tracking-eyebrow);
      text-transform: uppercase;
      align-self: center;
    }
    dd {
      margin: 0;
      overflow-wrap: anywhere;
      color: var(--tl-ink);
      font-weight: 500;
      text-align: right;
    }
    .apply {
      min-height: 44px;
    }
  `,
})
export class ProductCardComponent {
  readonly product = input.required<CatalogueProduct>();
  readonly selected = output<CatalogueProduct>();
}
