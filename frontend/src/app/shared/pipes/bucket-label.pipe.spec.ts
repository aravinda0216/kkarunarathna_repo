import { BucketLabelPipe } from './bucket-label.pipe';

describe('BucketLabelPipe', () => {
  const pipe = new BucketLabelPipe();

  it('maps buckets to display labels', () => {
    expect(pipe.transform('CURRENT')).toBe('Current');
    expect(pipe.transform('DPD_30')).toBe('DPD-30');
    expect(pipe.transform('NPA')).toBe('NPA');
  });

  it('passes through unknown values and handles empties', () => {
    expect(pipe.transform('OTHER')).toBe('OTHER');
    expect(pipe.transform(null)).toBe('');
    expect(pipe.transform(undefined)).toBe('');
  });
});
