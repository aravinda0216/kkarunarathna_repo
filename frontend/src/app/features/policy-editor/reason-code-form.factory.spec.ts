import { createReasonCodeEntry, reasonCodeErrorCount, toReasonCode } from './reason-code-form.factory';

const BASE = { code: 'R-DOC-01', internal_description: 'Document failed', customer_message: 'Not verified' };

describe('reason code form factory', () => {
  it('builds an entry whose code is fixed and whose texts are editable', () => {
    const entry = createReasonCodeEntry(BASE, false);
    expect(entry.code).toBe('R-DOC-01');
    expect(entry.required).toBe(false);
    expect(entry.form.getRawValue()).toEqual({ internal_description: 'Document failed', customer_message: 'Not verified' });
  });

  it('counts the fields in error and trims the texts when rebuilding the API object', () => {
    const entry = createReasonCodeEntry(BASE, true);
    expect(reasonCodeErrorCount(entry.form)).toBe(0);
    entry.form.controls.customer_message.setValue('');
    entry.form.controls.internal_description.setValue('x'.repeat(301));
    expect(reasonCodeErrorCount(entry.form)).toBe(2);
    entry.form.setValue({ internal_description: '  a ', customer_message: ' b  ' });
    expect(toReasonCode(entry)).toEqual({ code: 'R-DOC-01', internal_description: 'a', customer_message: 'b' });
  });
});
