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

export function reviewUpdate(field, { index, value, confirm = false, attested = false } = {}) {
  if (confirm) return { action: "confirm", candidate_index: index };
  if (!field.candidates.length) return { action: "manual", value: value.trim() };
  const update = { action: "correct", candidate_index: index, value: value.trim() };
  if (attested) update.transcription_attested = true;
  return update;
}

export function evidenceBox(evidence, page) {
  if (!evidence?.bbox || !page || evidence.page_number !== page.page_number) return null;
  const { page_width: width, page_height: height } = page;
  const [x0, y0, x1, y1] = evidence.bbox;
  if (![width, height, x0, y0, x1, y1].every(Number.isFinite) ||
      width <= 0 || height <= 0 || x1 <= x0 || y1 <= y0) return null;
  return { x: x0 / width, y: y0 / height, w: (x1 - x0) / width, h: (y1 - y0) / height };
}

// Candidate locations carry their own stored page geometry.
export function candidateBox(candidate) {
  const geometry = candidate?.geometry;
  if (!geometry?.bbox || !Array.isArray(geometry.bbox)) return null;
  const [x0, y0, x1, y1] = geometry.bbox;
  const { page_width: width, page_height: height } = geometry;
  if (![width, height, x0, y0, x1, y1].every(Number.isFinite) ||
      width <= 0 || height <= 0 || x1 <= x0 || y1 <= y0) return null;
  return { x: x0 / width, y: y0 / height, w: (x1 - x0) / width, h: (y1 - y0) / height };
}

export const FINDING_STATUS = {
  passed: "PASS",
  needs_attention: "FIX",
  manual_review: "CHECK",
  insufficient_information: "CHECK",
  not_applicable: "NA",
};

export const CANONICAL_FROM_BADGE = {
  FIX: "needs_attention",
  CHECK: "manual_review",
  PASS: "passed",
  NA: "not_applicable",
};

export const STATUS_LABEL = {
  needs_attention: "Needs attention",
  manual_review: "Manual review",
  insufficient_information: "Missing information",
  passed: "Passed",
  not_applicable: "Not applicable",
};

export const FINDING_ORDER = [
  "needs_attention", "manual_review", "insufficient_information", "passed", "not_applicable",
];

export function badgeStatus(status) {
  return FINDING_STATUS[status] ?? status;
}

export function canonicalStatus(status) {
  return FINDING_STATUS[status] ? status : (CANONICAL_FROM_BADGE[status] ?? status);
}

export function adaptFindings(result) {
  return (result?.findings ?? []).map((finding) => ({
    ...finding,
    canonical_status: canonicalStatus(finding.status),
    status: badgeStatus(finding.status),
  }));
}

export function reportFromResult(result) {
  const findings = adaptFindings(result);
  const counts = {
    needs_attention: 0, manual_review: 0, insufficient_information: 0, passed: 0, not_applicable: 0,
  };
  if (result?.status_counts) {
    for (const key of Object.keys(counts)) counts[key] = result.status_counts[key] ?? 0;
  } else {
    for (const finding of findings) {
      counts[finding.canonical_status] = (counts[finding.canonical_status] ?? 0) + 1;
    }
  }
  return {
    findings,
    report: {
      statusCounts: counts,
      inputRevision: result?.input_revision ?? null,
      validUntil: result?.valid_until ?? null,
      rulepack: result?.rulepack ?? null,
      verifiedAt: result?.verified_at ?? null,
      deadlineRevision: result?.deadline_revision ?? null,
      sources: result?.sources ?? [],
      verificationId: result?.verification_id ?? null,
    },
  };
}
