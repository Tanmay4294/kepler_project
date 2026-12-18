export const DOCUMENT_CATEGORIES = Object.freeze({
  marksheet: "marksheet",
  income: "income_certificate",
  category: "category_certificate",
  disability: "disability_certificate",
});

export function requiredDocs(a, uploaded = []) {
  const docs = [
    { slot: "marksheet", label: "Class XII marksheet", rules: "R7, R8, R9" },
    { slot: "income", label: "Family income certificate", rules: "R4, R7" },
  ];
  if ((a.category && a.category !== "general") || uploaded.some((doc) => doc.category === DOCUMENT_CATEGORIES.category))
    docs.push({ slot: "category", label: "Category certificate", rules: "R7" });
  if (a.has_disability || uploaded.some((doc) => doc.category === DOCUMENT_CATEGORIES.disability))
    docs.push({ slot: "disability", label: "Disability certificate", rules: "R7" });
  return docs;
}

const MAX_BYTES = 10 * 1024 * 1024;

export function validateFile(file) {
  if (!/\.(pdf|jpe?g|png)$/i.test(file.name))
    return "Please upload a PDF, JPG or PNG file.";
  if (file.size > MAX_BYTES)
    return "This file is larger than 10 MiB. Try a smaller scan.";
  if (file.size === 0) return "This file is empty. Please choose another.";
  return null;
}

export const missingSlots = (docs, uploaded) =>
  docs.filter((d) => !uploaded.some((doc) => doc.category === DOCUMENT_CATEGORIES[d.slot]));

export const extractionLabel = (status) => ({
  extracted: "Text read",
  partial: "Some pages read",
  unreadable: "No readable text",
  ocr_unavailable: "OCR unavailable",
  processing_failed: "Text processing failed",
  ocr_required: "OCR required",
}[status] ?? "Text status unavailable");
