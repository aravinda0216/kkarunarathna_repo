import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { PublishDialogComponent } from './publish-dialog.component';

describe('PublishDialogComponent', () => {
  let fixture: ComponentFixture<PublishDialogComponent>;
  let root: HTMLElement;
  const close = vi.fn();

  beforeEach(() => {
    close.mockReset();
    TestBed.configureTestingModule({
      providers: [
        { provide: MAT_DIALOG_DATA, useValue: { nextVersion: 3 } },
        { provide: MatDialogRef, useValue: { close } },
      ],
    });
    fixture = TestBed.createComponent(PublishDialogComponent);
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  const note = (): HTMLTextAreaElement => root.querySelector('textarea') as HTMLTextAreaElement;
  const confirm = (): HTMLButtonElement => root.querySelector('button[type="submit"]') as HTMLButtonElement;

  function type(value: string): void {
    note().value = value;
    note().dispatchEvent(new Event('input'));
    note().dispatchEvent(new Event('blur'));
    fixture.detectChanges();
  }

  it('names the version it will create and explains immutability', () => {
    expect(root.querySelector('h2')?.textContent).toContain('Publish new policy version');
    expect(root.querySelector('.description')?.textContent).toContain('version 3');
    expect(root.querySelector('.description')?.textContent).toContain('cannot be edited');
  });

  it('AC1: requires a non-empty change note before Publish is enabled', () => {
    expect(confirm().disabled).toBe(true);
    type('   ');
    expect(confirm().disabled).toBe(true);
    expect(root.querySelector('mat-error')?.textContent).toContain('A change note is required');
    expect(note().getAttribute('aria-invalid')).toBe('true');
    type('Raise PERSONAL minimum income');
    expect(confirm().disabled).toBe(false);
    expect(root.querySelector('mat-error')).toBeNull();
  });

  it('closes with the trimmed note on confirm', () => {
    type('  Raise PERSONAL minimum income  ');
    root.querySelector<HTMLFormElement>('form')?.dispatchEvent(new Event('submit'));
    expect(close).toHaveBeenCalledWith('Raise PERSONAL minimum income');
  });

  it('does not close when submitted empty (Enter key)', () => {
    root.querySelector<HTMLFormElement>('form')?.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    expect(close).not.toHaveBeenCalled();
    expect(root.querySelector('mat-error')?.textContent).toContain('A change note is required');
  });

  it('limits the note to 500 characters', () => {
    type('x'.repeat(501));
    expect(confirm().disabled).toBe(true);
    expect(root.querySelector('mat-error')?.textContent).toContain('at most 500');
  });

  it('closes without a note on cancel', () => {
    root.querySelector<HTMLButtonElement>('button.cancel')?.click();
    expect(close).toHaveBeenCalledWith();
  });
});
