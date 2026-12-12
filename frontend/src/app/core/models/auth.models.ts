// Generated from specs/design/api-contracts.schema.json (component-map rule 6). Do not fork by hand.
import type { Money } from './common.models';
import type { Role } from './enums';

export interface UserView {
  id: string;
  display_name: string;
  role: Role;
}

export interface ApplicantProfileView {
  full_name: string;
  date_of_birth: string;
  declared_monthly_income: Money;
  pan_masked: string;
  aadhaar_masked: string;
}

export interface MeView {
  id: string;
  display_name: string;
  role: Role;
  profile: ApplicantProfileView | null;
}

export interface SignInRequest {
  user_id: string;
}

export interface SignInResponse {
  token: string;
  token_type: 'Bearer';
  user: UserView;
}

export interface UserPage {
  items: UserView[];
  total: number;
  limit: number;
  offset: number;
}

export interface BusinessDateView {
  business_date: string;
  last_eod_business_date: string | null;
  last_eod_run_at: string | null;
}

export interface AdvanceBusinessDateRequest {
  days: number;
}
