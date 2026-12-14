import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type {
  PolicyEditorMetadata,
  PolicyProduct,
  PolicyValidateRequest,
  PolicyVersionDetail,
} from '../../core/models/policy.models';
import { PolicyEditorStore } from './policy-editor.store';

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
const VEHICLE: PolicyProduct = { ...PERSONAL, code: 'VEHICLE', name: 'Vehicle Loan', annual_rate: '9.50' };

const ACTIVE: PolicyVersionDetail = {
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

const METADATA: PolicyEditorMetadata = {
  required_reason_codes: ['A-OK-01'],
  document_types: [
    { document_type: 'ADDRESS_PROOF', label: 'Address proof' },
    { document_type: 'ID_PROOF', label: 'ID proof' },
  ],
};

describe('PolicyEditorStore', () => {
  let store: PolicyEditorStore;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [PolicyEditorStore, provideHttpClient(), provideHttpClientTesting()],
    });
    store = TestBed.inject(PolicyEditorStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  function flushLoad(active: PolicyVersionDetail = ACTIVE): void {
    store.load();
    http.expectOne('/api/v1/policies/active').flush(active);
    http.expectOne('/api/v1/policies/editor-metadata').flush(METADATA);
  }

  it('starts in the loading state with nothing to publish', () => {
    expect(store.loadState()).toBe('loading');
    expect(store.products()).toEqual([]);
    expect(store.canPublish()).toBe(false);
  });

  it('AC1: loads the active version, one form per product and the document types', () => {
    flushLoad();
    expect(store.loadState()).toBe('ready');
    expect(store.active()?.version).toBe(3);
    expect(store.products().map((entry) => entry.code)).toEqual(['PERSONAL', 'VEHICLE']);
    expect(store.products()[1]?.form.controls.annual_rate.value).toBe('9.50');
    expect(store.documentTypes()).toEqual(METADATA.document_types);
    expect(store.errorCount()).toBe(0);
    expect(store.canPublish()).toBe(true);
  });

  it('reports a failed load and recovers on retry', () => {
    store.load();
    http.expectOne('/api/v1/policies/active').flush({}, { status: 500, statusText: 'Server Error' });
    http.match('/api/v1/policies/editor-metadata');
    expect(store.loadState()).toBe('failed');
    flushLoad();
    expect(store.loadState()).toBe('ready');
  });

  it('AC2: counts errors across products and disables Publish while any exist', () => {
    flushLoad();
    const [personal, vehicle] = store.products();
    personal?.form.controls.min_age.setValue('60');
    personal?.form.controls.max_age.setValue('21');
    vehicle?.form.controls.annual_rate.setValue('0');
    expect(store.errorCount()).toBe(2);
    expect(store.canPublish()).toBe(false);
    personal?.form.controls.max_age.setValue('65');
    vehicle?.form.controls.annual_rate.setValue('9.75');
    expect(store.errorCount()).toBe(0);
    expect(store.canPublish()).toBe(true);
  });

  it('AC4: removing every document is an error that blocks Publish', () => {
    flushLoad();
    store.products()[0]?.form.controls.required_documents.setValue([]);
    expect(store.errorCount()).toBe(1);
    expect(store.canPublish()).toBe(false);
  });

  it('validates the edited document with the server and reports a valid result', () => {
    flushLoad();
    store.products()[1]?.form.controls.annual_rate.setValue('10.25');
    store.checkWithServer();
    expect(store.serverCheck().state).toBe('checking');
    expect(store.canPublish()).toBe(false);
    const request = http.expectOne('/api/v1/policies/validate');
    const body = request.request.body as PolicyValidateRequest;
    expect(body.document).toEqual({
      ...ACTIVE.document,
      products: [PERSONAL, { ...VEHICLE, annual_rate: '10.25' }],
    });
    request.flush({ valid: true, errors: [] });
    expect(store.serverCheck()).toEqual({ state: 'valid', errors: [] });
  });

  it('keeps the server errors when the document is invalid, and clears them on the next edit', () => {
    flushLoad();
    store.checkWithServer();
    const errors = [{ product_code: null, field: 'reason_codes', message: 'Required reason code missing: R-SCR-02' }];
    http.expectOne('/api/v1/policies/validate').flush({ valid: false, errors });
    expect(store.serverCheck()).toEqual({ state: 'invalid', errors });
    const name = store.products()[0]?.form.controls.name;
    name?.setValue('Personal Loan');
    expect(store.serverCheck().state).toBe('invalid');
    name?.setValue('Personal Loan 2');
    expect(store.serverCheck().state).toBe('idle');
  });

  it('reports a failed server check', () => {
    flushLoad();
    store.checkWithServer();
    http.expectOne('/api/v1/policies/validate').flush({}, { status: 503, statusText: 'Unavailable' });
    expect(store.serverCheck().state).toBe('failed');
  });

  it('never sends an invalid document or checks before loading', () => {
    store.checkWithServer();
    flushLoad();
    store.products()[0]?.form.controls.annual_rate.setValue('0');
    store.checkWithServer();
    http.expectNone('/api/v1/policies/validate');
    expect(store.serverCheck().state).toBe('idle');
  });
});
