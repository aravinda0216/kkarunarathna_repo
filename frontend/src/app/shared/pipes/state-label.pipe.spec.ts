import { StateLabelPipe } from './state-label.pipe';

describe('StateLabelPipe', () => {
  const pipe = new StateLabelPipe();

  it('maps states to labels', () => {
    expect(pipe.transform('DOCS_PENDING')).toBe('Documents pending');
    expect(pipe.transform('AUTO_APPROVED')).toBe('Auto approved');
  });

  it('passes through unknown values and handles empties', () => {
    expect(pipe.transform('MYSTERY')).toBe('MYSTERY');
    expect(pipe.transform(null)).toBe('');
    expect(pipe.transform(undefined)).toBe('');
  });
});
