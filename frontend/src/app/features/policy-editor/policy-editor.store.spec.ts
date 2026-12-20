import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type {
  PolicyEditorMetadata,
  PolicyProduct,
  PolicyPublishRequest,
  PolicyVersionDetail,
} from '../../core/models/policy.models';
import { errorInterceptor } from '../../core/http/error.interceptor';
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
      providers: [PolicyEditorStore, provideHttpClient(withInterceptors([errorInterceptor])), provideHttpClientTesting()],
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

  const UPDATED = { ...ACTIVE, version: 4, change_note: 'Raise rate' };

  function flushReload(active: PolicyVersionDetail): void {
    http.expectOne('/api/v1/policies/active').flush(active);
    http.expectOne('/api/v1/policies/editor-metadata').flush(METADATA);
  }

  it('AC1: publishes the edited document with the change note, then reloads quietly', () => {
    flushLoad();
    store.products()[1]?.form.controls.annual_rate.setValue('10.25');
    expect(store.nextVersion()).toBe(4);
    const published: number[] = [];
    store.publish('Raise vehicle rate').subscribe((summary) => published.push(summary.version));
    expect(store.publishState()).toBe('publishing');
    expect(store.canPublish()).toBe(false);
    const request = http.expectOne({ method: 'POST', url: '/api/v1/policies' });
    const body = request.request.body as PolicyPublishRequest;
    expect(body.change_note).toBe('Raise vehicle rate');
    expect(body.document).toEqual({ ...ACTIVE.document, products: [PERSONAL, { ...VEHICLE, annual_rate: '10.25' }] });
    request.flush({ ...UPDATED, document: undefined });
    expect(published).toEqual([4]);
    expect(store.loadState()).toBe('ready');
    flushReload({ ...UPDATED, document: ACTIVE.document });
    expect(store.active()?.version).toBe(4);
    expect(store.publishState()).toBe('idle');
  });

  it('AC2: a 422 puts each message on its product field and opens that product', () => {
    flushLoad();
    store.publish('Rename').subscribe();
    http.expectOne('/api/v1/policies').flush(
      {
        code: 'VALIDATION_ERROR',
        message: 'Invalid',
        details: {
          errors: [
            { product_code: 'VEHICLE', field: 'name', message: 'Product name must be 1 to 60 characters' },
            { product_code: null, field: 'change_note', message: 'Change note is required' },
          ],
        },
      },
      { status: 422, statusText: 'Unprocessable' },
    );
    const name = store.products()[1]?.form.controls.name;
    expect(name?.errors).toEqual({ server: 'Product name must be 1 to 60 characters' });
    expect(store.openCodes()).toEqual(['VEHICLE']);
    expect(store.publishState()).toBe('failed');
    expect(store.publishProblem()).toEqual({ count: 2, details: ['Policy · change_note: Change note is required'] });
    expect(store.canPublish()).toBe(false);
    name?.setValue('Vehicle Loan');
    expect(store.canPublish()).toBe(true);
  });

  it('reports a non-validation failure without touching the forms', () => {
    flushLoad();
    store.publish('Note').subscribe();
    http.expectOne('/api/v1/policies').flush({}, { status: 503, statusText: 'Unavailable' });
    expect(store.publishState()).toBe('failed');
    expect(store.publishProblem()).toEqual({ count: 0, details: [] });
    expect(store.canPublish()).toBe(true);
  });

  it('never publishes before loading or while a form has an error', () => {
    store.publish('Note').subscribe();
    flushLoad();
    store.products()[0]?.form.controls.annual_rate.setValue('0');
    store.publish('Note').subscribe();
    http.expectNone('/api/v1/policies');
    expect(store.publishState()).toBe('idle');
  });

  describe('reason codes (E4-S3)', () => {
    const WITH_CODES: PolicyVersionDetail = {
      ...ACTIVE,
      document: {
        ...ACTIVE.document,
        reason_codes: [
          { code: 'A-OK-01', internal_description: 'All rules passed', customer_message: 'Good news' },
          { code: 'R-DOC-01', internal_description: 'Document failed', customer_message: 'We could not verify' },
        ],
      },
    };
    const NEW_CODE = { code: 'R-CUS-01', internal_description: 'Custom internal', customer_message: 'Custom message' };

    it('AC1: lists every code with its texts and marks the engine-required ones', () => {
      flushLoad(WITH_CODES);
      expect(store.reasonCodes().map((entry) => [entry.code, entry.required])).toEqual([
        ['A-OK-01', true],
        ['R-DOC-01', false],
      ]);
      expect(store.reasonCodes()[1]?.form.getRawValue()).toEqual({
        internal_description: 'Document failed',
        customer_message: 'We could not verify',
      });
    });

    it('AC1: an empty description or message is a Required error that blocks Publish', () => {
      flushLoad(WITH_CODES);
      const form = store.reasonCodes()[1]?.form;
      form?.controls.customer_message.setValue('  ');
      expect(form?.controls.customer_message.errors).toEqual({ required: 'Required' });
      expect(store.errorCount()).toBe(1);
      expect(store.canPublish()).toBe(false);
      form?.controls.customer_message.setValue('Fixed');
      expect(store.canPublish()).toBe(true);
    });

    it('AC1: texts are limited to the 300 characters the backend accepts', () => {
      flushLoad(WITH_CODES);
      const control = store.reasonCodes()[1]?.form.controls.internal_description;
      control?.setValue('x'.repeat(301));
      expect(store.errorCount()).toBe(1);
      control?.setValue('x'.repeat(300));
      expect(store.errorCount()).toBe(0);
    });

    it('AC2: adds a new, deletable reason code at the end of the list', () => {
      flushLoad(WITH_CODES);
      expect(store.addReasonCode(NEW_CODE)).toBe(true);
      const added = store.reasonCodes().at(-1);
      expect(added?.code).toBe('R-CUS-01');
      expect(added?.required).toBe(false);
      expect(store.errorCount()).toBe(0);
    });

    it('AC2: a duplicate code is refused and the list is unchanged', () => {
      flushLoad(WITH_CODES);
      expect(store.addReasonCode({ ...NEW_CODE, code: 'a-ok-01' })).toBe(false);
      expect(store.reasonCodes()).toHaveLength(2);
    });

    it('AC2: deletes an optional code but never an engine-required one', () => {
      flushLoad(WITH_CODES);
      expect(store.removeReasonCode('A-OK-01')).toBe(false);
      expect(store.removeReasonCode('R-DOC-01')).toBe(true);
      expect(store.removeReasonCode('R-UNKNOWN-01')).toBe(false);
      expect(store.reasonCodes().map((entry) => entry.code)).toEqual(['A-OK-01']);
    });

    it('publishes the edited, added and removed reason codes', () => {
      flushLoad(WITH_CODES);
      store.reasonCodes()[0]?.form.controls.customer_message.setValue('  Edited  ');
      store.addReasonCode(NEW_CODE);
      store.removeReasonCode('R-DOC-01');
      store.publish('Reason codes').subscribe();
      const body = http.expectOne({ method: 'POST', url: '/api/v1/policies' }).request.body as PolicyPublishRequest;
      expect(body.document.reason_codes).toEqual([
        { code: 'A-OK-01', internal_description: 'All rules passed', customer_message: 'Edited' },
        NEW_CODE,
      ]);
    });
  });

  describe('add product (E4-S3)', () => {
    it('AC3: opens an empty product that blocks Publish until it is complete', () => {
      flushLoad();
      store.addProduct();
      const entry = store.products().at(-1);
      expect(store.products()).toHaveLength(3);
      expect(store.addedProduct()).toBe(entry);
      expect(entry?.code).toBe('');
      expect(entry?.codeControl?.value).toBe('');
      expect(entry?.form.controls.name.value).toBe('');
      expect(entry?.form.controls.required_documents.value).toEqual([]);
      expect(store.errorCount()).toBeGreaterThan(0);
      expect(store.canPublish()).toBe(false);
    });

    it('AC3: a product code that duplicates an existing one must be unique', () => {
      flushLoad();
      store.addProduct();
      const code = store.products().at(-1)?.codeControl;
      code?.setValue('PERSONAL');
      expect(code?.errors).toEqual({ unique: 'Product code must be unique' });
      code?.setValue('GOLD');
      expect(code?.errors).toBeNull();
    });

    it('AC3: two new products cannot share a code, and fixing one clears the other', () => {
      flushLoad();
      store.addProduct();
      store.addProduct();
      const [first, second] = store.products().slice(-2);
      first?.codeControl?.setValue('GOLD');
      second?.codeControl?.setValue('GOLD');
      expect(first?.codeControl?.errors).toEqual({ unique: 'Product code must be unique' });
      expect(second?.codeControl?.errors).toEqual({ unique: 'Product code must be unique' });
      second?.codeControl?.setValue('SILVER');
      expect(first?.codeControl?.errors).toBeNull();
    });

    it('AC3: a code outside the backend pattern is an error', () => {
      flushLoad();
      store.addProduct();
      const code = store.products().at(-1)?.codeControl;
      code?.setValue('gold');
      expect(code?.errors).toEqual({ codeFormat: 'Use 2-20 capital letters, digits or _' });
      code?.setValue('');
      expect(code?.errors).toEqual({ required: 'Enter a value' });
    });

    it('AC4: publishes a valid GOLD product with its code and decimal strings', () => {
      flushLoad();
      store.addProduct();
      const entry = store.products().at(-1);
      entry?.codeControl?.setValue(' GOLD ');
      entry?.form.setValue({
        name: 'Gold Loan',
        min_monthly_income: '10000.00',
        min_age: '21',
        max_age: '70',
        min_amount: '25000.00',
        max_amount: '1000000.00',
        min_tenure_months: '6',
        max_tenure_months: '36',
        annual_rate: '9.00',
        auto_approve_score: '680',
        auto_reject_score: '540',
        required_documents: [{ document_type: 'ID_PROOF', label: 'ID proof' }],
      });
      expect(store.errorCount()).toBe(0);
      expect(entry?.code).toBe('GOLD');
      store.publish('Add GOLD').subscribe();
      const body = http.expectOne({ method: 'POST', url: '/api/v1/policies' }).request.body as PolicyPublishRequest;
      expect(body.document.products.at(-1)).toEqual({
        code: 'GOLD',
        name: 'Gold Loan',
        min_monthly_income: '10000.00',
        min_age: 21,
        max_age: 70,
        min_amount: '25000.00',
        max_amount: '1000000.00',
        min_tenure_months: 6,
        max_tenure_months: 36,
        annual_rate: '9.00',
        auto_approve_score: 680,
        auto_reject_score: 540,
        required_documents: [{ document_type: 'ID_PROOF', label: 'ID proof' }],
      });
    });

    it('a server error for a new product lands on its form and opens it', () => {
      flushLoad();
      store.addProduct();
      const entry = store.products().at(-1);
      entry?.codeControl?.setValue('GOLD');
      entry?.form.patchValue({ name: 'Gold Loan' });
      entry?.form.controls.required_documents.setValue([{ document_type: 'ID_PROOF', label: 'ID proof' }]);
      for (const key of ['min_monthly_income', 'min_amount', 'max_amount', 'annual_rate'] as const) {
        entry?.form.controls[key].setValue('10.00');
      }
      entry?.form.controls.max_amount.setValue('20.00');
      entry?.form.patchValue({
        min_age: '21',
        max_age: '60',
        min_tenure_months: '6',
        max_tenure_months: '12',
        auto_approve_score: '700',
        auto_reject_score: '500',
      });
      store.publish('Add GOLD').subscribe();
      http.expectOne('/api/v1/policies').flush(
        {
          code: 'VALIDATION_ERROR',
          message: 'Invalid',
          details: { errors: [{ product_code: 'GOLD', field: 'name', message: 'Product name taken' }] },
        },
        { status: 422, statusText: 'Unprocessable' },
      );
      expect(entry?.form.controls.name.errors).toEqual({ server: 'Product name taken' });
      expect(store.openCodes()).toEqual(['GOLD']);
    });
  });
});
