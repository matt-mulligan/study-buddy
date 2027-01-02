export const BATCH_SIZES = [10, 20, 50, 100]

/** Reads a number someone typed or saved. Null if it is not a size that can be used. */
export function parseBatchSize(value: string | null, max: number): number | null {
  const size = Number(value)
  return value?.trim() && Number.isInteger(size) && size >= 1 && size <= max ? size : null
}
