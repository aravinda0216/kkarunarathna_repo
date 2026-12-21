import type { HttpTestingController } from '@angular/common/http/testing';
import type { PolicyPublishRequest, PolicyVersionDetail } from '../../core/models/policy.models';
import type { PolicyEditorStore } from './policy-editor.store';
import { createStoreHarness } from './policy-editor.store.fixtures';

describe('PolicyEditorStore', () => {
  let store: PolicyEditorStore;
  let http: HttpTestingController;
  let flushLoad: (active?: PolicyVersionDetail) => void;

  beforeEach(() => {
    ({ store, http, flushLoad } = createStoreHarness());
  });

  afterEach(() => http.verify());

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
