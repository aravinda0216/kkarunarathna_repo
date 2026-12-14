import { MaskPanPipe } from './mask-pan.pipe';

describe('MaskPanPipe', () => {
  const pipe = new MaskPanPipe();

  it('masks all but the four digits', () => {
    expect(pipe.transform('ABCDE1234F')).toBe('XXXXX1234X');
    expect(pipe.transform(' abcde1234f ')).toBe('XXXXX1234X');
  });

  it('leaves an already masked value unchanged', () => {
    expect(pipe.transform('XXXXX1234X')).toBe('XXXXX1234X');
  });

  it('fully masks malformed values and handles empties', () => {
    expect(pipe.transform('12345')).toBe('XXXXXXXXXX');
    expect(pipe.transform(null)).toBe('');
    expect(pipe.transform(undefined)).toBe('');
    expect(pipe.transform('')).toBe('');
  });
});
