import type { DocumentPageResponse } from "@/types/api";

export const PAGE_BATCH_SIZE = 100;

/**
 * Merge incoming material pages into existing pages without duplicates,
 * preserving ascending page_number order.
 */
export function mergeMaterialPages(
  existing: DocumentPageResponse[],
  incoming: DocumentPageResponse[]
): DocumentPageResponse[] {
  const byPage = new Map<number, DocumentPageResponse>();
  for (const page of existing) {
    byPage.set(page.page_number, page);
  }
  for (const page of incoming) {
    byPage.set(page.page_number, page);
  }
  return Array.from(byPage.values()).sort((a, b) => a.page_number - b.page_number);
}

/**
 * Compute the next [fromPage, toPage] batch using total_pages from the API.
 * Returns null when all pages up to totalPages have been loaded.
 */
export function getNextPageBatchRange(
  loadedPages: DocumentPageResponse[],
  totalPages: number,
  batchSize: number = PAGE_BATCH_SIZE
): { fromPage: number; toPage: number } | null {
  if (totalPages <= 0) return null;
  const highestLoaded =
    loadedPages.length > 0
      ? Math.max(...loadedPages.map((p) => p.page_number))
      : 0;
  if (highestLoaded >= totalPages) return null;
  const fromPage = highestLoaded + 1;
  const toPage = Math.min(totalPages, fromPage + batchSize - 1);
  return { fromPage, toPage };
}
