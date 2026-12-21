import { type ComponentFixture, TestBed } from '@angular/core/testing';
import { ReasonCodesTableComponent, type NewReasonCode } from './reason-codes-table.component';
import { type ReasonCodeEntry, createReasonCodeEntry } from './reason-code-form.factory';

function makeEntries(): readonly ReasonCodeEntry[] {
  return [
  createReasonCodeEntry({ code: 'A-OK-01', internal_description: 'All rules passed', customer_message: 'Good news' }, true),
  createReasonCodeEntry({ code: 'R-AGE-01', internal_description: 'Age out of range', customer_message: 'Age not accepted' }, true),
  createReasonCodeEntry({ code: 'R-DOC-01', internal_description: 'Document failed', customer_message: 'Not verified' }, false),
  ];
}

describe('ReasonCodesTableComponent', () => {
  let fixture: ComponentFixture<ReasonCodesTableComponent>;
  let root: HTMLElement;
  let added: NewReasonCode[];
  let removed: string[];
  let entries: readonly ReasonCodeEntry[];

  beforeEach(() => {
    fixture = TestBed.createComponent(ReasonCodesTableComponent);
    root = fixture.nativeElement as HTMLElement;
    added = [];
    removed = [];
    entries = makeEntries();
    fixture.componentInstance.added.subscribe((value) => added.push(value));
    fixture.componentInstance.removed.subscribe((code) => removed.push(code));
    fixture.componentRef.setInput('entries', entries);
    fixture.detectChanges();
  });

  function field(label: string): HTMLInputElement | HTMLTextAreaElement {
    return root.querySelector(`[aria-label="${label}"]`) as HTMLInputElement;
  }

  function type(label: string, value: string): void {
    const control = root.querySelector<HTMLInputElement | HTMLTextAreaElement>(label);
    if (control === null) {
      throw new Error(`no control ${label}`);
    }
    control.value = value;
    control.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  function submitAdd(): void {
    root.querySelector('form')?.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
  }

  function fillAdd(code: string, internal = 'Internal text', customer = 'Customer text'): void {
    type('input[name="code"]', code);
    type('input[name="internal_description"]', internal);
    type('input[name="customer_message"]', customer);
  }

  function deleteButton(code: string): HTMLButtonElement {
    return root.querySelector(`button[data-delete="${code}"]`) as HTMLButtonElement;
  }

  it('AC1: lists every code with its editable internal description and customer message', () => {
    const rows = root.querySelectorAll('tbody tr');
    expect(rows).toHaveLength(3);
    expect(Array.from(rows).map((row) => row.querySelector('.code')?.textContent?.trim())).toEqual([
      'A-OK-01',
      'R-AGE-01',
      'R-DOC-01',
    ]);
    const textareas = rows[2]?.querySelectorAll('textarea') ?? [];
    expect(textareas[0]?.value).toBe('Document failed');
    expect(textareas[1]?.value).toBe('Not verified');
    expect(root.querySelector('caption')?.textContent).toContain('Reason codes');
  });

  it('AC1: gives each field an accessible name that includes its code', () => {
    const labels = Array.from(root.querySelectorAll('tbody tr:last-child textarea')).map((el) => el.getAttribute('aria-label'));
    expect(labels).toEqual(['Internal description for R-DOC-01', 'Customer message for R-DOC-01']);
    expect(field('Customer message for R-DOC-01').value).toBe('Not verified');
  });

  it('AC1: editing a field updates the entry form', () => {
    type('textarea[aria-label="Customer message for R-DOC-01"]', 'Updated');
    expect(entries[2]?.form.controls.customer_message.value).toBe('Updated');
  });

  it('AC1: an empty value shows Required under the field', () => {
    type('textarea[aria-label="Customer message for R-AGE-01"]', '   ');
    const row = root.querySelectorAll('tbody tr')[1] as HTMLElement;
    expect(row.querySelector('mat-error')?.textContent?.trim()).toBe('Required');
    expect(row.querySelector('textarea[aria-label="Customer message for R-AGE-01"]')?.getAttribute('aria-invalid')).toBe('true');
    type('textarea[aria-label="Customer message for R-AGE-01"]', 'Age not accepted');
    expect(row.querySelector('mat-error')).toBeNull();
  });

  it('AC2: the delete control of an engine-required code is disabled and explains why', () => {
    const button = deleteButton('R-AGE-01');
    expect(button.disabled).toBe(true);
    expect(button.getAttribute('aria-label')).toBe('Delete R-AGE-01 (required by the rules engine)');
    expect(root.querySelectorAll('.lock')).toHaveLength(2);
    button.click();
    expect(removed).toEqual([]);
  });

  it('AC2: an optional code can be deleted', () => {
    const button = deleteButton('R-DOC-01');
    expect(button.disabled).toBe(false);
    expect(button.getAttribute('aria-label')).toBe('Delete R-DOC-01');
    button.click();
    expect(removed).toEqual(['R-DOC-01']);
  });

  it('shows no error on the add form before it is touched or submitted', () => {
    expect(root.querySelector('form mat-error')).toBeNull();
  });

  it('AC2: adds a code with both texts, normalising the code and resetting the form', () => {
    fillAdd(' r-cus-01 ', ' Custom internal ', ' Custom message ');
    submitAdd();
    expect(added).toEqual([{ code: 'R-CUS-01', internal_description: 'Custom internal', customer_message: 'Custom message' }]);
    expect((root.querySelector('input[name="code"]') as HTMLInputElement).value).toBe('');
    expect(root.querySelector('form mat-error')).toBeNull();
  });

  it('AC2: a duplicate code shows Code already exists and is not added', () => {
    fillAdd('R-AGE-01');
    submitAdd();
    expect(added).toEqual([]);
    expect(root.querySelector('form mat-error')?.textContent?.trim()).toBe('Code already exists');
  });

  it('AC2: an empty submission asks for every field and a malformed code is explained', () => {
    submitAdd();
    const errors = Array.from(root.querySelectorAll('form mat-error')).map((el) => el.textContent?.trim());
    expect(errors).toEqual(['Required', 'Required', 'Required']);
    fillAdd('EMPLOYER-1');
    submitAdd();
    expect(root.querySelector('form mat-error')?.textContent?.trim()).toBe('Use the format X-XXX-00, e.g. R-EMP-01');
    expect(added).toEqual([]);
  });
});
