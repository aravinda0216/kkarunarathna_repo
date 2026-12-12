// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.
import type { Money, Rate } from './common.models';
import type { RequiredDocument } from './policy.models';

export interface CatalogueProduct {
  product_code: string;
  product_name: string;
  min_monthly_income: Money;
  min_age: number;
  max_age: number;
  min_amount: Money;
  max_amount: Money;
  min_tenure_months: number;
  max_tenure_months: number;
  annual_rate: Rate;
  required_documents: RequiredDocument[];
}

export interface Catalogue {
  policy_version: number;
  products: CatalogueProduct[];
}
