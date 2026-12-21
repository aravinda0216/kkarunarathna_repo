import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type {
  PolicyEditorMetadata,
  PolicyProduct,
  PolicyVersionDetail,
} from '../../core/models/policy.models';
import { errorInterceptor } from '../../core/http/error.interceptor';
import { PolicyEditorStore } from './policy-editor.store';

export const PERSONAL: PolicyProduct = {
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
export const VEHICLE: PolicyProduct = { ...PERSONAL, code: 'VEHICLE', name: 'Vehicle Loan', annual_rate: '9.50' };

export const ACTIVE: PolicyVersionDetail = {
  version: 3,
  status: 'ACTIVE',
  published_by: 'u-policy-manager',
  published_by_name: 'Priya Nair',
  published_at: '2026-12-12T09:00:00Z',
  change_note: 'Rate review',
  source: 'EDITOR',
  document: {
    schema_version: 1,
    products: [PERSONAL, VEHICLE],
    reason_codes: [{ code: 'A-OK-01', internal_description: 'ok', customer_message: 'ok' }],
  },
};

export const METADATA: PolicyEditorMetadata = {
  required_reason_codes: ['A-OK-01'],
  document_types: [
    { document_type: 'ADDRESS_PROOF', label: 'Address proof' },
    { document_type: 'ID_PROOF', label: 'ID proof' },
  ],
};

export interface StoreHarness {
  readonly store: PolicyEditorStore;
  readonly http: HttpTestingController;
  readonly flushLoad: (active?: PolicyVersionDetail) => void;
}

/** Configures TestBed with the editor store and the HTTP test backend. */
export function createStoreHarness(): StoreHarness {
  TestBed.configureTestingModule({
    providers: [PolicyEditorStore, provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()],
  });
  const store = TestBed.inject(PolicyEditorStore);
  const http = TestBed.inject(HttpTestingController);
  const flushLoad = (active: PolicyVersionDetail = ACTIVE): void => {
    store.load();
    http.expectOne('/api/v1/policies/active').flush(active);
    http.expectOne('/api/v1/policies/editor-metadata').flush(METADATA);
  };
  return { store, http, flushLoad };
}
