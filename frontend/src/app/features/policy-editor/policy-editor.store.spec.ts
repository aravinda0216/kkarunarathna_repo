import type { HttpTestingController } from '@angular/common/http/testing';
import type { PolicyPublishRequest, PolicyVersionDetail } from '../../core/models/policy.models';
import type { PolicyEditorStore } from './policy-editor.store';
import { PERSONAL } from './policy-editor.fixtures';
import { EDITED_ACTIVE, METADATA, VEHICLE, createStoreHarness } from './policy-editor.store.fixtures';

describe('PolicyEditorStore', () => {
  let store: PolicyEditorStore;
  let http: HttpTestingController;
  let flushLoad: (active?: PolicyVersionDetail) => void;

  beforeEach(() => {
    ({ store, http, flushLoad } = createStoreHarness());
  });

  afterEach(() => http.verify());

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

  const UPDATED = { ...EDITED_ACTIVE, version: 4, change_note: 'Raise rate' };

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
    expect(body.document).toEqual({ ...EDITED_ACTIVE.document, products: [PERSONAL, { ...VEHICLE, annual_rate: '10.25' }] });
    request.flush({ ...UPDATED, document: undefined });
    expect(published).toEqual([4]);
    expect(store.loadState()).toBe('ready');
    flushReload({ ...UPDATED, document: EDITED_ACTIVE.document });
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

});
