export function selected(rows, a, b) {
  return [...new Set([a, b])]
    .map((k) => rows.find((r) => r.code === k))
    .filter(Boolean);
}
export const questions = {
  care: [
    "Is the practice taking new patients for ongoing care?",
    "Are there catchment or eligibility rules?",
    "How do I join or update a request?",
    "Who will confirm the match and how should I follow up?",
  ],
  check: [
    "What is the physician’s full registered name and registration number?",
    "Which province or territory covers this practice?",
    "Do the name, number and current status match the regulator’s record?",
    "Are there published conditions or details I should clarify with the regulator?",
  ],
};
