import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { ConfirmDialogComponent, type ConfirmDialogData } from './confirm-dialog.component';

@Component({ selector: 'tl-host', template: '', imports: [MatDialogModule] })
class HostComponent {}

describe('ConfirmDialogComponent', () => {
  afterEach(() => {
    TestBed.inject(MatDialog).closeAll();
  });

  async function open(data: ConfirmDialogData) {
    TestBed.createComponent(HostComponent);
    const dialog = TestBed.inject(MatDialog);
    const ref = dialog.open<ConfirmDialogComponent, ConfirmDialogData, boolean>(
      ConfirmDialogComponent,
      { data },
    );
    TestBed.tick();
    await new Promise((resolve) => setTimeout(resolve));
    TestBed.tick();
    return { ref, dialog };
  }

  function buttons(): HTMLButtonElement[] {
    return Array.from(document.querySelectorAll<HTMLButtonElement>('mat-dialog-actions button'));
  }

  it('shows title, message and default labels, and confirms with true', async () => {
    const { ref } = await open({ title: 'Disburse loan', message: 'Release the funds?' });
    const closed = new Promise<boolean | undefined>((resolve) => {
      ref.afterClosed().subscribe(resolve);
    });
    expect(document.body.textContent).toContain('Disburse loan');
    expect(document.body.textContent).toContain('Release the funds?');
    const [cancel, confirm] = buttons();
    expect(cancel?.textContent?.trim()).toBe('Cancel');
    expect(confirm?.textContent?.trim()).toBe('Confirm');
    confirm?.click();
    expect(await closed).toBe(true);
  });

  it('uses custom labels and cancels with false', async () => {
    const { ref } = await open({
      title: 'Reject',
      message: 'Sure?',
      confirmLabel: 'Reject now',
      cancelLabel: 'Keep',
    });
    const closed = new Promise<boolean | undefined>((resolve) => {
      ref.afterClosed().subscribe(resolve);
    });
    const [cancel, confirm] = buttons();
    expect(confirm?.textContent?.trim()).toBe('Reject now');
    expect(cancel?.textContent?.trim()).toBe('Keep');
    cancel?.click();
    expect(await closed).toBe(false);
  });
});
