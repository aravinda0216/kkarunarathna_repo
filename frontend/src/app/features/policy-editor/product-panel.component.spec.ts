import { ChangeDetectionStrategy, Component } from '@angular/core';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import type { PolicyProduct, RequiredDocument } from '../../core/models/policy.models';
import type { ProductEntry } from './policy-editor.store';
import { createNewProductEntry } from './new-product-entry';
import { POLICY_MESSAGES } from './policy-validators';
import { FIELD_SECTIONS, createProductForm } from './product-form.factory';
import { ProductPanelComponent } from './product-panel.component';

const PERSONAL: PolicyProduct = {
  code: 'PERSONAL',
  name: 'Personal Loan',
  min_monthly_income: '25000.00',
  min_age: 21,
  max_age: 58,
  min_amount: '50000.00',
  max_amount: '1500000.00',
  min_tenure_months: 12,
  max_tenure_months: 60,
  annual_rate: '13.50',
  auto_approve_score: 750,
  auto_reject_score: 600,
  required_documents: [{ document_type: 'ID_PROOF', label: 'ID proof' }],
};
const TYPES: readonly RequiredDocument[] = [{ document_type: 'ID_PROOF', label: 'ID proof' }];

@Component({
  imports: [ProductPanelComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<tl-product-panel [entry]="entry" [documentTypes]="types" [expanded]="true" [readOnly]="readOnly" />`,
})
class HostComponent {
  readonly entry: ProductEntry = { code: PERSONAL.code, form: createProductForm(PERSONAL) };
  readonly types = TYPES;
  readOnly = false;
}

describe('ProductPanelComponent', () => {
  let fixture: ComponentFixture<HostComponent>;
  let root: HTMLElement;

  beforeEach(() => {
    fixture = TestBed.createComponent(HostComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  function field(key: string): HTMLInputElement {
    return root.querySelector(`#personal-${key}`) as HTMLInputElement;
  }

  function enter(key: string, value: string): void {
    const input = field(key);
    input.value = value;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  function errorFor(key: string): string {
    return (field(key).closest('mat-form-field')?.querySelector('mat-error')?.textContent ?? '').trim();
  }

  function header(): string {
    return root.querySelector('mat-expansion-panel-header')?.textContent ?? '';
  }

  it('AC1: shows the product in an expandable panel with its code, name and terms', () => {
    expect(root.querySelector('mat-expansion-panel')).not.toBeNull();
    expect(header()).toContain('PERSONAL');
    expect(header()).toContain('Personal Loan');
    expect(header()).toContain('13.50% p.a.');
    expect(header()).toContain('12–60 months');
    expect(header()).toContain('No errors');
  });

  it('AC1/AC5: every threshold field has an associated label and is pre-filled', () => {
    const values: Record<string, string> = { ...createProductForm(PERSONAL).getRawValue() } as never;
    for (const spec of FIELD_SECTIONS.flatMap((section) => section.fields)) {
      const input = field(spec.key);
      const label = root.querySelector(`label[for="${input.id}"]`);
      expect(label?.textContent).toContain(spec.label);
      expect(input.value).toBe(values[spec.key]);
    }
    expect(root.querySelectorAll('legend').length).toBe(FIELD_SECTIONS.length + 1);
  });

  it('AC1: shows money values in rupees as a hint', () => {
    expect(root.textContent).toContain('Shown as ₹15,00,000.00');
  });

  it("AC2: min age 60 and max age 21 shows 'Minimum age must be less than maximum age' on the field", () => {
    enter('min_age', '60');
    enter('max_age', '21');
    expect(errorFor('min_age')).toBe(POLICY_MESSAGES.age);
    const input = field('min_age');
    expect(input.getAttribute('aria-invalid')).toBe('true');
    const errorId = input.closest('mat-form-field')?.querySelector('mat-error')?.id ?? 'missing';
    expect(input.getAttribute('aria-describedby')).toContain(errorId);
    expect(header()).toContain('1 error');
  });

  it('AC3: reversed cut-offs, a score outside 300-900 and a rate of 0 each show a field error', () => {
    enter('auto_reject_score', '760');
    expect(errorFor('auto_reject_score')).toBe(POLICY_MESSAGES.cutoffs);
    enter('auto_approve_score', '950');
    expect(errorFor('auto_approve_score')).toBe(POLICY_MESSAGES.scoreRange);
    enter('annual_rate', '0');
    expect(errorFor('annual_rate')).toBe(POLICY_MESSAGES.rate);
    expect(header()).toContain('2 errors');
  });

  it('draws the score band from valid cut-offs and hides it while they are in error', () => {
    expect(root.querySelector('.band-legend')?.textContent).toMatch(/Reject below 600.*Review 600–749.*Approve 750\+/s);
    const zones = Array.from(root.querySelectorAll<HTMLElement>('.zone')).map((zone) => zone.style.flexGrow);
    expect(zones).toEqual(['300', '150', '150']);
    enter('auto_reject_score', '760');
    expect(root.querySelector('.band-legend')).toBeNull();
  });

  it('AC4: hosts the required-documents chips and shows the error when the last is removed', () => {
    root.querySelector<HTMLButtonElement>('button[matChipRemove]')?.click();
    fixture.detectChanges();
    expect(root.textContent).toContain(POLICY_MESSAGES.documents);
    expect(header()).toContain('1 error');
  });

  it('E4-S4: read-only mode shows every value in readonly inputs without add or remove controls', () => {
    fixture = TestBed.createComponent(HostComponent);
    fixture.componentInstance.readOnly = true;
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
    expect(field('min_age').readOnly).toBe(true);
    expect(field('min_age').value).toBe('21');
    expect(root.querySelectorAll('input[readonly]').length).toBe(FIELD_SECTIONS.flatMap((s) => s.fields).length);
    expect(root.querySelector('.read-only')).not.toBeNull();
    expect(root.querySelector('[placeholder="Add a document type"]')).toBeNull();
    expect(root.querySelector('button[matchipremove]')).toBeNull();
    expect(root.textContent).toContain('ID proof');
  });
});

@Component({
  imports: [ProductPanelComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <tl-product-panel [entry]="first" [documentTypes]="[]" [expanded]="true" />
    <tl-product-panel [entry]="second" [documentTypes]="[]" [expanded]="true" />
  `,
})
class NewProductsHost {
  readonly first: ProductEntry = createNewProductEntry(() => ['PERSONAL']);
  readonly second: ProductEntry = createNewProductEntry(() => []);
}

describe('ProductPanelComponent for a new product (E4-S3)', () => {
  let fixture: ComponentFixture<NewProductsHost>;
  let root: HTMLElement;

  beforeEach(() => {
    fixture = TestBed.createComponent(NewProductsHost);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  function codeInputs(): HTMLInputElement[] {
    return Array.from(root.querySelectorAll<HTMLInputElement>('.new-product-code input'));
  }

  it('shows an editable product code, a New header and the errors of the empty form', () => {
    expect(codeInputs()).toHaveLength(2);
    const header = root.querySelector('mat-expansion-panel-header')?.textContent ?? '';
    expect(header).toContain('New product');
    expect(header).toMatch(/13\s+errors/);
  });

  it('gives each new product its own field ids', () => {
    const ids = Array.from(root.querySelectorAll('input')).map((input) => input.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it('shows the duplicate-code message under the code field and follows the typed code in the header', () => {
    const [input] = codeInputs();
    if (input === undefined) {
      throw new Error('no code input');
    }
    input.value = 'PERSONAL';
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(root.querySelector('.new-product-code mat-error')?.textContent).toContain('Product code must be unique');
    expect(root.querySelector('mat-expansion-panel-header .code')?.textContent).toContain('PERSONAL');
  });
});
