export const FIELD_STATUS = {
  missing: "Missing",
  pending: "Awaiting review",
  ambiguous: "Needs review",
  confirmed: "Confirmed",
  corrected: "Corrected",
  manual: "Entered manually",
};

export const isReviewed = (field) => Boolean(field.review);

export function fieldLabel(key) {
  return ({
    father_name: "Father’s name",
    mother_name: "Mother’s name",
    parent_guardian_name: "Parent or guardian’s name",
    annual_family_income: "Annual family income (₹)",
  })[key] ?? key.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
}

export function adaptField(field) {
  return { ...field, label: fieldLabel(field.key) };
}

export function reviewUpdate(field, { index, value, confirm = false } = {}) {
  if (confirm) return { action: "confirm", candidate_index: index };
  if (!field.candidates.length) return { action: "manual", value: value.trim() };
  return { action: "correct", candidate_index: index, value: value.trim() };
}

export function evidenceBox(evidence, page) {
  if (!evidence?.bbox || !page || evidence.page_number !== page.page_number) return null;
  const { page_width: width, page_height: height } = page;
  const [x0, y0, x1, y1] = evidence.bbox;
  if (![width, height, x0, y0, x1, y1].every(Number.isFinite) ||
      width <= 0 || height <= 0 || x1 <= x0 || y1 <= y0) return null;
  return { x: x0 / width, y: y0 / height, w: (x1 - x0) / width, h: (y1 - y0) / height };
}

const FINDING_STATUS = {
  passed: "PASS",
  needs_attention: "FIX",
  manual_review: "CHECK",
  insufficient_information: "CHECK",
  not_applicable: "NA",
};

export function adaptFindings(result) {
  return result.findings.map((finding) => ({
    ...finding,
    status: FINDING_STATUS[finding.status] ?? finding.status,
  }));
}
