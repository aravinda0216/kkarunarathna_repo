import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import {
  RejectDocumentDialogComponent,
  type RejectDocumentDialogData,
} from './reject-document-dialog.component';

describe('RejectDocumentDialogComponent', () => {
  let fixture: ComponentFixture<RejectDocumentDialogComponent>;
  let root: HTMLElement;
  const close = vi.fn();

  beforeEach(() => {
    close.mockReset();
    const data: RejectDocumentDialogData = { documentLabel: 'Salary slip', applicationId: 'APP-000011' };
    TestBed.configureTestingModule({
      providers: [
        { provide: MAT_DIALOG_DATA, useValue: data },
        { provide: MatDialogRef, useValue: { close } },
      ],
    });
    fixture = TestBed.createComponent(RejectDocumentDialogComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  const confirm = (): HTMLButtonElement => root.querySelector('button[type="submit"]') as HTMLButtonElement;
  const submit = (): void => {
    confirm().click();
    fixture.detectChanges();
  };
  const reason = (): HTMLTextAreaElement => root.querySelector('textarea') as HTMLTextAreaElement;

  function type(value: string): void {
    reason().value = value;
    reason().dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('names the document in the title', () => {
    expect(root.querySelector('h2')?.textContent).toContain('Reject Salary slip');
  });

  it('keeps the confirm button disabled until a reason is typed', () => {
    expect(confirm().disabled).toBe(true);
    type('Image is cut off');
    expect(confirm().disabled).toBe(false);
  });

  it('treats a whitespace-only reason as empty', () => {
    type('   ');
    expect(confirm().disabled).toBe(true);
    submit();
    expect(close).not.toHaveBeenCalled();
  });

  it('closes with the trimmed reason', () => {
    type('  Image is cut off at the bottom  ');
    submit();
    expect(close).toHaveBeenCalledWith('Image is cut off at the bottom');
  });
});
