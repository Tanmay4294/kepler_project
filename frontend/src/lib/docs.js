// answers use the same snake_case keys as the backend
export function requiredDocs(a) {
  const docs = [
    { slot: "marksheet", label: "Class XII marksheet", rules: "R7, R8, R9" },
    { slot: "income", label: "Family income certificate", rules: "R4, R7" },
  ];
  if (a.category && a.category !== "general")
    docs.push({ slot: "category", label: "Category certificate", rules: "R7" });
  if (a.has_disability)
    docs.push({ slot: "disability", label: "Disability certificate", rules: "R7" });
  return docs;
}

const OK_TYPES = ["application/pdf", "image/jpeg", "image/png"];
const MAX_BYTES = 5 * 1024 * 1024; // agree the same limit with the backend

export function validateFile(file) {
  if (!OK_TYPES.includes(file.type))
    return "Please upload a PDF, JPG or PNG file.";
  if (file.size > MAX_BYTES)
    return "This file is larger than 5 MB. Try a smaller scan.";
  if (file.size === 0) return "This file is empty. Please choose another.";
  return null;
}

export const missingSlots = (docs, uploaded) =>
  docs.filter((d) => !uploaded[d.slot]);
