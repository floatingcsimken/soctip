/** Paging that wraps around: after the last page comes the first, before the first the last. */
export function wrap(index: number, delta: number, count: number): number {
  if (count <= 0) return 0
  return (((index + delta) % count) + count) % count
}
