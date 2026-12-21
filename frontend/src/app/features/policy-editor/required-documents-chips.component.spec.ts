import { ChangeDetectionStrategy, Component } from '@angular/core';
import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { FormControl } from '@angular/forms';
import type { RequiredDocument } from '../../core/models/policy.models';
import { POLICY_MESSAGES, nonEmptyList } from './policy-validators';
import { RequiredDocumentsChipsComponent } from './required-documents-chips.component';

const ID: RequiredDocument = { document_type: 'ID_PROOF', label: 'ID proof' };
const ADDRESS: RequiredDocument = { document_type: 'ADDRESS_PROOF', label: 'Address proof' };
const SLIPS: RequiredDocument = { document_type: 'SALARY_SLIPS_3M', label: 'Salary slips (last 3 months)' };

@Component({
  imports: [RequiredDocumentsChipsComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<tl-required-documents-chips [control]="control" [documentTypes]="types" inputId="docs-1" [readOnly]="readOnly" />`,
})
class HostComponent {
  readonly control = new FormControl<RequiredDocument[]>([ID, ADDRESS], {
    nonNullable: true,
    validators: [nonEmptyList(POLICY_MESSAGES.documents)],
  });
  readonly types: readonly RequiredDocument[] = [ADDRESS, ID, SLIPS];
  readOnly = false;
}

describe('RequiredDocumentsChipsComponent', () => {
  let fixture: ComponentFixture<HostComponent>;
  let host: HostComponent;
  let root: HTMLElement;

  beforeEach(() => {
    fixture = TestBed.createComponent(HostComponent);
    host = fixture.componentInstance;
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
  });

  function chipLabels(): string[] {
    return Array.from(root.querySelectorAll('mat-chip-row')).map((row) =>
      (row.querySelector('.doc-label')?.textContent ?? '').trim(),
    );
  }

  function input(): HTMLInputElement {
    return root.querySelector('input') as HTMLInputElement;
  }

  function type(text: string): void {
    const field = input();
    field.focus();
    field.value = text;
    field.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  function pressEnter(): void {
    input().dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', keyCode: 13, bubbles: true }));
    fixture.detectChanges();
  }

  function options(): string[] {
    return Array.from(document.querySelectorAll('mat-option')).map((option) => (option.textContent ?? '').trim());
  }

  it('AC1: shows the documents as chips in order with a labelled input', () => {
    expect(chipLabels()).toEqual(['ID proof', 'Address proof']);
    expect(root.querySelector('mat-label')?.textContent).toContain('Required documents');
    expect(root.querySelector('label')?.getAttribute('for')).toBe('docs-1');
    expect(input().id).toBe('docs-1');
  });

  it('AC5: keeps the combobox input outside the chip grid (axe aria-required-children)', () => {
    const grid = root.querySelector('mat-chip-grid');
    expect(grid).not.toBeNull();
    expect(grid?.contains(input())).toBe(false);
    expect(input().getAttribute('role')).toBe('combobox');
  });

  it('AC5: every remove button has an accessible name', () => {
    const names = Array.from(root.querySelectorAll('button[matChipRemove]')).map((b) => b.getAttribute('aria-label'));
    expect(names).toEqual(['Remove ID proof', 'Remove Address proof']);
  });

  it('AC4: removes a chip with its remove button', () => {
    root.querySelector<HTMLButtonElement>('button[matChipRemove]')?.click();
    fixture.detectChanges();
    expect(host.control.value).toEqual([ADDRESS]);
    expect(chipLabels()).toEqual(['Address proof']);
  });

  it('AC4/AC5: removes a focused chip with the Delete key', () => {
    const action = root.querySelector<HTMLElement>('mat-chip-row .mat-mdc-chip-action');
    action?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Delete', keyCode: 46, bubbles: true }));
    fixture.detectChanges();
    expect(host.control.value).toEqual([ADDRESS]);
  });

  it("AC4: removing the last document shows 'At least one required document is needed'", () => {
    host.control.setValue([ID]);
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('button[matChipRemove]')?.click();
    fixture.detectChanges();
    expect(host.control.value).toEqual([]);
    const error = root.querySelector('mat-error');
    expect(error?.textContent).toContain(POLICY_MESSAGES.documents);
    expect(input().getAttribute('aria-describedby')).toContain(error?.id ?? 'missing');
  });

  it('AC4: offers only document types not already required, filtered by the typed text', () => {
    type('');
    expect(options()).toEqual(['Salary slips (last 3 months)']);
    host.control.setValue([ID]);
    type('add');
    expect(options()).toEqual(['Address proof']);
    type('zzz');
    expect(options()).toEqual([]);
  });

  it('AC4: adds a document picked from the autocomplete and clears the input', async () => {
    type('sal');
    (document.querySelector('mat-option') as HTMLElement).click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(host.control.value).toEqual([ID, ADDRESS, SLIPS]);
    expect(input().value).toBe('');
  });

  it('AC5: Enter adds a document whose label or code was typed in full', async () => {
    type('salary slips (last 3 months)');
    pressEnter();
    await fixture.whenStable();
    expect(host.control.value).toEqual([ID, ADDRESS, SLIPS]);
    expect(input().value).toBe('');
  });

  it('ignores Enter on unknown or already-required documents, keeping the typed text', () => {
    type('Passport');
    pressEnter();
    type('ID_PROOF');
    pressEnter();
    expect(host.control.value).toEqual([ID, ADDRESS]);
    expect(input().value).toBe('ID_PROOF');
  });

  it('E4-S4: read-only keeps the chips but has no input, remove button or hint', () => {
    fixture = TestBed.createComponent(HostComponent);
    fixture.componentInstance.readOnly = true;
    root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
    expect(chipLabels()).toEqual(['ID proof', 'Address proof']);
    expect(root.querySelector('input')).toBeNull();
    expect(root.querySelector('button[matchipremove]')).toBeNull();
    expect(root.querySelector('mat-hint')).toBeNull();
  });
});
