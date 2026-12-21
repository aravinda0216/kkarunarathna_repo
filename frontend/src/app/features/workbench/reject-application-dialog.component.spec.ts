import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import {
  RejectApplicationDialogComponent,
  type RejectApplicationDialogData,
} from './reject-application-dialog.component';

const POLICY = {
  version: 3,
  status: 'ACTIVE',
  document: {
    schema_version: 1,
    products: [],
    reason_codes: [
      { code: 'R-DOC-01', internal_description: 'Documents could not be verified', customer_message: 'm' },
      { code: 'R-SCR-01', internal_description: 'Credit score below cut-off', customer_message: 'm' },
    ],
  },
};

describe('RejectApplicationDialogComponent', () => {
  let fixture: ComponentFixture<RejectApplicationDialogComponent>;
  let http: HttpTestingController;
  let root: HTMLElement;
  const close = vi.fn();

  beforeEach(() => {
    close.mockReset();
    const data: RejectApplicationDialogData = { applicationId: 'APP-000011', policyVersion: 3 };
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: MAT_DIALOG_DATA, useValue: data },
        { provide: MatDialogRef, useValue: { close } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(RejectApplicationDialogComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  const confirm = (): HTMLButtonElement => root.querySelector('button[type="submit"]') as HTMLButtonElement;
  const select = (): HTMLSelectElement => root.querySelector('select') as HTMLSelectElement;
  const comment = (): HTMLTextAreaElement => root.querySelector('textarea') as HTMLTextAreaElement;

  function loadPolicy(): void {
    http.expectOne('/api/v1/policies/3').flush(POLICY);
    fixture.detectChanges();
  }

  function fill(code: string, text: string): void {
    select().value = code;
    select().dispatchEvent(new Event('change'));
    comment().value = text;
    comment().dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('lists the reason codes of the pinned policy version', () => {
    loadPolicy();
    const options = Array.from(select().options).map((o) => o.textContent?.trim());
    expect(options).toEqual([
      'Choose a reason code',
      'R-DOC-01 - Documents could not be verified',
      'R-SCR-01 - Credit score below cut-off',
    ]);
  });

  it('keeps Confirm disabled until a code and a comment are given', () => {
    loadPolicy();
    expect(confirm().disabled).toBe(true);
    fill('R-DOC-01', '');
    expect(confirm().disabled).toBe(true);
    fill('', 'Documents were not usable');
    expect(confirm().disabled).toBe(true);
    fill('R-DOC-01', 'Documents were not usable');
    expect(confirm().disabled).toBe(false);
  });

  it('closes with the reason code and trimmed comment', () => {
    loadPolicy();
    fill('R-SCR-01', '  Score too low for this product  ');
    confirm().click();
    expect(close).toHaveBeenCalledWith({ reason_code: 'R-SCR-01', comment: 'Score too low for this product' });
  });

  it('shows an error and keeps Confirm disabled when the policy cannot be loaded', () => {
    http.expectOne('/api/v1/policies/3').flush({ code: 'INTERNAL_ERROR', message: 'x' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('could not be loaded');
    expect(confirm().disabled).toBe(true);
  });

  it('shows field errors and closes nothing when the invalid form is submitted', () => {
    loadPolicy();
    (root.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    const text = root.textContent ?? '';
    expect(text).toContain('Choose a reason code');
    expect(text).toContain('Enter a comment explaining the rejection');
    expect(close).not.toHaveBeenCalled();
  });
});
