import assert from "node:assert/strict";
import test from "node:test";
import {
  getNextPageBatchRange,
  mergeMaterialPages,
  PAGE_BATCH_SIZE,
} from "./materialPages.ts";

function makePage(pageNumber) {
  return {
    page_number: pageNumber,
    extraction_method: "tesseract_ocr",
    text: `Page ${pageNumber}`,
    extracted_text: `Page ${pageNumber}`,
    corrected_text: null,
    is_corrected: false,
    extraction_confidence: 0.6,
    needs_review: true,
    page_status: "low_confidence",
  };
}

test("paginates 176-page material into 1-100 and 101-176 without duplicates", () => {
  const batch1 = Array.from({ length: 100 }, (_, i) => makePage(i + 1));
  const merged1 = mergeMaterialPages([], batch1);
  assert.equal(merged1.length, 100);

  const next = getNextPageBatchRange(merged1, 176, PAGE_BATCH_SIZE);
  assert.deepEqual(next, { fromPage: 101, toPage: 176 });

  // Simulate overlapping/duplicate page 100 in batch2
  const batch2 = [makePage(100), ...Array.from({ length: 76 }, (_, i) => makePage(i + 101))];
  const merged2 = mergeMaterialPages(merged1, batch2);
  assert.equal(merged2.length, 176);
  assert.deepEqual(
    merged2.map((p) => p.page_number),
    Array.from({ length: 176 }, (_, i) => i + 1)
  );
  assert.equal(getNextPageBatchRange(merged2, 176, PAGE_BATCH_SIZE), null);
});

test("materials with fewer than 100 pages require no additional batch", () => {
  const pages = Array.from({ length: 42 }, (_, i) => makePage(i + 1));
  const merged = mergeMaterialPages([], pages);
  assert.equal(merged.length, 42);
  assert.equal(getNextPageBatchRange(merged, 42, PAGE_BATCH_SIZE), null);
});
