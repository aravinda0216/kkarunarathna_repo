import { Pipe, type PipeTransform } from '@angular/core';
import { BUCKET_LABELS, type Bucket } from '../../core/models/enums';

/** Display label for a delinquency bucket ('DPD_30' -> 'DPD-30'); unknown values pass through. */
@Pipe({ name: 'bucketLabel' })
export class BucketLabelPipe implements PipeTransform {
  transform(value: Bucket | string | null | undefined): string {
    if (value === null || value === undefined) {
      return '';
    }
    return Object.hasOwn(BUCKET_LABELS, value) ? BUCKET_LABELS[value as Bucket] : value;
  }
}
