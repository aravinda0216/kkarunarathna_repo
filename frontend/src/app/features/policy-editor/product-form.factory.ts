/**
 * Typed reactive form per policy product. Every value is held as text so money and rates stay
 * decimal strings end to end; integers are converted only when the document is rebuilt.
 */
import { FormControl, FormGroup, type ValidatorFn } from '@angular/forms';
import type { PolicyProduct, RequiredDocument } from '../../core/models/policy.models';
import {
  POLICY_MESSAGES,
  SCORE_MAX,
  SCORE_MIN,
  amountString,
  lessThanSibling,
  nonEmptyList,
  positiveDecimal,
  rateString,
  requiredText,
  textWithin,
  wholeNumberWithin,
} from './policy-validators';

export interface ProductControls {
  name: FormControl<string>;
  min_monthly_income: FormControl<string>;
  min_age: FormControl<string>;
  max_age: FormControl<string>;
  min_amount: FormControl<string>;
  max_amount: FormControl<string>;
  min_tenure_months: FormControl<string>;
  max_tenure_months: FormControl<string>;
  annual_rate: FormControl<string>;
  auto_approve_score: FormControl<string>;
  auto_reject_score: FormControl<string>;
  required_documents: FormControl<RequiredDocument[]>;
}

export type ProductForm = FormGroup<ProductControls>;
export type ProductField = Exclude<keyof ProductControls, 'required_documents'>;
export type FieldKind = 'text' | 'money' | 'integer' | 'rate';

export interface FieldSpec {
  readonly key: ProductField;
  readonly label: string;
  readonly kind: FieldKind;
  readonly suffix?: string;
  readonly hint?: string;
}

export interface FieldSection {
  readonly title: string;
  readonly fields: readonly FieldSpec[];
  /** Draw the reject / review / approve band under these fields. */
  readonly showsScoreBand?: boolean;
}

/** Display order and labels of every editable product field, grouped as in the mockup. */
export const FIELD_SECTIONS: readonly FieldSection[] = [
  {
    title: 'Eligibility',
    fields: [
      { key: 'name', label: 'Product name', kind: 'text', hint: 'Shown on the applicant catalogue' },
      { key: 'min_monthly_income', label: 'Minimum monthly income', kind: 'money' },
      { key: 'min_age', label: 'Minimum age', kind: 'integer', suffix: 'years' },
      { key: 'max_age', label: 'Maximum age', kind: 'integer', suffix: 'years' },
    ],
  },
  {
    title: 'Loan terms',
    fields: [
      { key: 'min_amount', label: 'Minimum amount', kind: 'money' },
      { key: 'max_amount', label: 'Maximum amount', kind: 'money' },
      { key: 'min_tenure_months', label: 'Minimum tenure', kind: 'integer', suffix: 'months' },
      { key: 'max_tenure_months', label: 'Maximum tenure', kind: 'integer', suffix: 'months' },
      { key: 'annual_rate', label: 'Annual interest rate', kind: 'rate', suffix: '% p.a.' },
    ],
  },
  {
    title: 'Score cut-offs',
    showsScoreBand: true,
    fields: [
      { key: 'auto_approve_score', label: 'Auto-approve score', kind: 'integer', hint: 'At or above: approved automatically' },
      { key: 'auto_reject_score', label: 'Auto-reject score', kind: 'integer', hint: 'Below: rejected automatically' },
    ],
  },
];

const INTEGER_FIELDS = [
  'min_age',
  'max_age',
  'min_tenure_months',
  'max_tenure_months',
  'auto_approve_score',
  'auto_reject_score',
] as const;

/** Each pair re-validates `dependent` whenever `source` changes (the cross-field rule sits on it). */
const DEPENDENCIES: readonly (readonly [ProductField, ProductField])[] = [
  ['max_age', 'min_age'],
  ['max_amount', 'min_amount'],
  ['max_tenure_months', 'min_tenure_months'],
  ['auto_approve_score', 'auto_reject_score'],
];

function control(value: string | number, validators: ValidatorFn[]): FormControl<string> {
  return new FormControl(String(value), { nonNullable: true, validators: [requiredText(), ...validators] });
}

function scoreControl(value: string | number, extra: ValidatorFn[] = []): FormControl<string> {
  return control(value, [wholeNumberWithin(SCORE_MIN, SCORE_MAX, POLICY_MESSAGES.scoreRange), ...extra]);
}

/** Every value a product form is seeded with: a loaded product, or blanks for a new one. */
export type ProductValues = Record<ProductField, string | number> & Pick<PolicyProduct, 'required_documents'>;

const BLANK_PRODUCT: ProductValues = {
  name: '',
  min_monthly_income: '',
  min_age: '',
  max_age: '',
  min_amount: '',
  max_amount: '',
  min_tenure_months: '',
  max_tenure_months: '',
  annual_rate: '',
  auto_approve_score: '',
  auto_reject_score: '',
  required_documents: [],
};

function buildControls(product: ProductValues): ProductControls {
  const age = (): ValidatorFn => wholeNumberWithin(18, 100, POLICY_MESSAGES.ageRange);
  const tenure = (): ValidatorFn => wholeNumberWithin(1, 600, POLICY_MESSAGES.tenureRange);
  return {
    name: control(product.name, [textWithin(60, POLICY_MESSAGES.nameLength)]),
    min_monthly_income: control(product.min_monthly_income, [amountString()]),
    min_age: control(product.min_age, [age(), lessThanSibling('max_age', 'integer', POLICY_MESSAGES.age, 'ageOrder')]),
    max_age: control(product.max_age, [age()]),
    min_amount: control(product.min_amount, [
      amountString(),
      positiveDecimal(POLICY_MESSAGES.amountPositive),
      lessThanSibling('max_amount', 'decimal', POLICY_MESSAGES.amount, 'amountOrder'),
    ]),
    max_amount: control(product.max_amount, [amountString()]),
    min_tenure_months: control(product.min_tenure_months, [
      tenure(),
      lessThanSibling('max_tenure_months', 'integer', POLICY_MESSAGES.tenure, 'tenureOrder'),
    ]),
    max_tenure_months: control(product.max_tenure_months, [tenure()]),
    annual_rate: control(product.annual_rate, [rateString(), positiveDecimal(POLICY_MESSAGES.rate)]),
    auto_approve_score: scoreControl(product.auto_approve_score),
    auto_reject_score: scoreControl(product.auto_reject_score, [
      lessThanSibling('auto_approve_score', 'integer', POLICY_MESSAGES.cutoffs, 'cutoffOrder'),
    ]),
    required_documents: new FormControl([...product.required_documents], {
      nonNullable: true,
      validators: [nonEmptyList(POLICY_MESSAGES.documents)],
    }),
  };
}

/** Builds the validated form for one product of the active policy document (or a blank one). */
export function createProductForm(product: ProductValues): ProductForm {
  const form = new FormGroup(buildControls(product));
  for (const [source, dependent] of DEPENDENCIES) {
    form.controls[source].valueChanges.subscribe(() => form.controls[dependent].updateValueAndValidity());
    form.controls[dependent].updateValueAndValidity();
  }
  return form;
}

/** The empty form behind 'Add product': every field is required, so it blocks Publish until filled. */
export function createBlankProductForm(): ProductForm {
  return createProductForm(BLANK_PRODUCT);
}

/** Number of fields (including the documents list) currently showing an error. */
export function productErrorCount(form: ProductForm): number {
  return Object.values(form.controls).filter((item) => item.errors !== null).length;
}

/** Rebuilds the API product from a form; call only for a valid form. */
export function toPolicyProduct(code: string, form: ProductForm): PolicyProduct {
  const raw = form.getRawValue();
  const text = (value: string): string => value.trim();
  const integers = Object.fromEntries(INTEGER_FIELDS.map((key) => [key, Number(text(raw[key]))])) as Record<
    (typeof INTEGER_FIELDS)[number],
    number
  >;
  return {
    code,
    name: text(raw.name),
    min_monthly_income: text(raw.min_monthly_income),
    min_amount: text(raw.min_amount),
    max_amount: text(raw.max_amount),
    annual_rate: text(raw.annual_rate),
    ...integers,
    required_documents: [...raw.required_documents],
  };
}

/** Valid, ordered cut-offs for the score band, or null while either is in error. */
export function scoreBand(form: ProductForm): { reject: number; approve: number } | null {
  const { auto_reject_score: reject, auto_approve_score: approve } = form.controls;
  if (reject.invalid || approve.invalid) {
    return null;
  }
  return { reject: Number(reject.value), approve: Number(approve.value) };
}
