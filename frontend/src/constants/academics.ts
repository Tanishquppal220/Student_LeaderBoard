export const PROGRAM_OPTIONS = ['BTech', 'MTech', 'BCA', 'MCA', 'BSc', 'MSc'];

export const BRANCH_OPTIONS = [
  'Computer Science & Engineering (CSE)',
  'AI & Machine Learning (AIML)',
  'Cybersecurity',
  'Artificial Intelligence & Data Science (AI/DS)',
  'Information Technology (IT)',
  'Electronics & Communication (ECE)',
  'Electrical & Electronics (EEE)',
  'Mechanical Engineering (MECH)',
  'Civil Engineering (CIVIL)',
];

export const BRANCH_SHORT_LABELS: Record<string, string> = {
  'Computer Science & Engineering (CSE)': 'CSE',
  'AI & Machine Learning (AIML)': 'AIML',
  Cybersecurity: 'Cybersecurity',
  'Artificial Intelligence & Data Science (AI/DS)': 'AI/DS',
  'Information Technology (IT)': 'IT',
  'Electronics & Communication (ECE)': 'ECE',
  'Electrical & Electronics (EEE)': 'EEE',
  'Mechanical Engineering (MECH)': 'MECH',
  'Civil Engineering (CIVIL)': 'CIVIL',
};

export function getBranchShortLabel(branch: string): string {
  if (!branch) return '';
  if (BRANCH_SHORT_LABELS[branch]) {
    return BRANCH_SHORT_LABELS[branch];
  }
  const parenMatch = /\(([^)]+)\)/.exec(branch);
  return parenMatch ? parenMatch[1] : branch;
}

export const BATCH_OPTIONS = [2024, 2025, 2026, 2027, 2028, 2029, 2030];
