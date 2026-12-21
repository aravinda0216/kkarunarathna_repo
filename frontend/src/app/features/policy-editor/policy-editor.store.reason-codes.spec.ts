import type { HttpTestingController } from '@angular/common/http/testing';
import type { PolicyPublishRequest, PolicyVersionDetail } from '../../core/models/policy.models';
import type { PolicyEditorStore } from './policy-editor.store';
import { EDITED_ACTIVE, createStoreHarness } from './policy-editor.store.fixtures';

describe('PolicyEditorStore', () => {
  let store: PolicyEditorStore;
  let http: HttpTestingController;
  let flushLoad: (active?: PolicyVersionDetail) => void;

  beforeEach(() => {
    ({ store, http, flushLoad } = createStoreHarness());
  });

  afterEach(() => http.verify());

  describe('reason codes (E4-S3)', () => {
    const WITH_CODES: PolicyVersionDetail = {
      ...EDITED_ACTIVE,
      document: {
        ...EDITED_ACTIVE.document,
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
});
