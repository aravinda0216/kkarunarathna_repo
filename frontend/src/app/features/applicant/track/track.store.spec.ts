import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { errorInterceptor } from '../../../core/http/error.interceptor';
import { detail, doc } from '../apply/apply.fixtures';
import { TrackStore } from './track.store';

describe('TrackStore', () => {
  let http: HttpTestingController;
  let store: TrackStore;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        TrackStore,
        provideHttpClient(withInterceptors([errorInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    store = TestBed.inject(TrackStore);
  });

  afterEach(() => http.verify());

  it('ignores a re-upload when no application is open', () => {
    store.reupload({ document: doc('DOC-1', 'ID proof', 'REJECTED'), file: new File(['x'], 'id.pdf') });
    http.expectNone(() => true);
    expect(store.busyDocumentId()).toBeNull();
  });

  it('discards the answer for an application that is no longer selected', () => {
    store.select('APP-000021');
    store.select('APP-000022');
    http.expectOne('/api/v1/applications/APP-000021').flush(detail({ id: 'APP-000021' }));
    expect(store.detail()).toBeNull();
    http.expectOne('/api/v1/applications/APP-000022').flush(detail({ id: 'APP-000022' }));
    expect(store.detail()?.id).toBe('APP-000022');
    expect(store.detailState()).toBe('ready');
  });

  it('discards a failure for an application that is no longer selected', () => {
    store.select('APP-000021');
    store.select('APP-000022');
    http.expectOne('/api/v1/applications/APP-000021').flush({}, { status: 500, statusText: 'Server Error' });
    expect(store.detailState()).toBe('loading');
    http.expectOne('/api/v1/applications/APP-000022').flush(detail({ id: 'APP-000022' }));
  });
});
