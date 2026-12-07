import React, { useEffect, useState } from 'react';
import {
  X,
  Plus,
  Sparkles,
  GitBranch,
  Star,
  Lock,
  Check,
  ChevronDown,
  ChevronUp,
  FileText,
  Search,
} from 'lucide-react';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { DocumentDropzone } from './DocumentDropzone';
import type { UploadSuccessData } from './DocumentDropzone';
import type { GitHubRepoSummary, GitHubReposResponse } from '../../types';

export type AchievementCategory =
  | 'certifications'
  | 'mooc-courses'
  | 'hackathons'
  | 'projects'
  | 'publications'
  | 'internships'
  | 'workshops'
  | 'leadership';

const CATEGORY_OPTIONS: Array<{ value: AchievementCategory; label: string }> = [
  { value: 'certifications', label: 'Certification' },
  { value: 'mooc-courses', label: 'MOOC Course' },
  { value: 'hackathons', label: 'Hackathon' },
  { value: 'projects', label: 'Technical Project' },
  { value: 'publications', label: 'Research Publication' },
  { value: 'internships', label: 'Internship Experience' },
  { value: 'workshops', label: 'Workshop' },
  { value: 'leadership', label: 'Leadership Role' },
];

const CURRENT_YEAR = new Date().getFullYear();

function parseCanonicalRepoKey(url?: string | null): string {
  if (!url) return '';
  const trimmed = url
    .trim()
    .replace(/\/+$/, '')
    .replace(/\.git$/i, '');
  const match = trimmed.match(/github\.com[/:]([^/\s]+)\/([^/\s]+)/i);
  if (match) {
    return `${match[1].toLowerCase()}/${match[2].toLowerCase()}`;
  }
  return trimmed.toLowerCase();
}

interface AddAchievementModalProps {
  isOpen: boolean;
  onClose: () => void;
  category: AchievementCategory;
  allowCategorySelect?: boolean;
  existingProjectUrls?: string[];
  onAdded: () => void;
}

export const AddAchievementModal: React.FC<AddAchievementModalProps> = ({
  isOpen,
  onClose,
  category,
  allowCategorySelect = false,
  existingProjectUrls = [],
  onAdded,
}) => {
  const { success, error } = useToast();
  const [isLoading, setIsLoading] = useState(false);
  const [selectedCategory, setSelectedCategory] =
    useState<AchievementCategory>(category);
  const [formData, setFormData] = useState<Record<string, string>>({});
  const [documentUpload, setDocumentUpload] = useState<UploadSuccessData | null>(null);

  // GitHub repository picker state (for projects)
  const [reposLoading, setReposLoading] = useState(false);
  const [githubConnected, setGithubConnected] = useState(false);
  const [githubUsername, setGithubUsername] = useState<string | null>(null);
  const [githubRepos, setGithubRepos] = useState<GitHubRepoSummary[]>([]);
  const [repoSearch, setRepoSearch] = useState('');
  const [useManualRepoUrl, setUseManualRepoUrl] = useState(false);
  const [showProjectOverrides, setShowProjectOverrides] = useState(false);

  const existingRepoKeys = new Set(
    existingProjectUrls.map(parseCanonicalRepoKey).filter(Boolean)
  );

  useEffect(() => {
    if (isOpen) {
      setSelectedCategory(category);
      setFormData({});
      setDocumentUpload(null);
      setRepoSearch('');
      setUseManualRepoUrl(false);
      setShowProjectOverrides(false);
    }
  }, [isOpen, category]);

  useEffect(() => {
    if (!isOpen || selectedCategory !== 'projects') return;
    let active = true;
    const fetchRepos = async () => {
      setReposLoading(true);
      try {
        const res = await apiClient.get<GitHubReposResponse>('/platforms/github/repos');
        if (!active) return;
        setGithubConnected(res.data.connected);
        setGithubUsername(res.data.username);
        setGithubRepos(res.data.repos || []);
        if (!res.data.connected || !res.data.repos?.length) {
          setUseManualRepoUrl(true);
        }
      } catch {
        if (!active) return;
        setGithubConnected(false);
        setGithubRepos([]);
        setUseManualRepoUrl(true);
      } finally {
        if (active) setReposLoading(false);
      }
    };
    fetchRepos();
    return () => {
      active = false;
    };
  }, [isOpen, selectedCategory]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isLoading) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, isLoading, onClose]);

  if (!isOpen) return null;

  const handleCategoryChange = (nextCategory: AchievementCategory) => {
    if (nextCategory === selectedCategory) return;
    setSelectedCategory(nextCategory);
    setFormData({});
    setDocumentUpload(null);
  };

  const handleChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>
  ) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const getCategoryTitle = () =>
    CATEGORY_OPTIONS.find((opt) => opt.value === selectedCategory)?.label ??
    'Achievement';

  const isEvaluatedCategory = [
    'projects',
    'certifications',
    'hackathons',
    'internships',
    'publications',
  ].includes(selectedCategory);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);

    try {
      const payload: Record<string, unknown> = {};

      if (selectedCategory === 'projects') {
        const ghUrl = formData.github_url?.trim() || formData.repo_url?.trim() || null;
        if (!ghUrl) {
          error('Please select a GitHub repository or enter a repository URL.');
          setIsLoading(false);
          return;
        }
        const canonicalKey = parseCanonicalRepoKey(ghUrl);
        if (canonicalKey && existingRepoKeys.has(canonicalKey)) {
          error('This GitHub repository has already been added to your portfolio.');
          setIsLoading(false);
          return;
        }
        payload.title = formData.title?.trim() || null;
        payload.description = formData.description?.trim() || null;
        // Parse comma-separated tech stack into Array<string>
        if (formData.tech_stack) {
          payload.tech_stack = formData.tech_stack
            .split(',')
            .map((t) => t.trim())
            .filter((t) => t.length > 0);
        } else {
          payload.tech_stack = [];
        }
        payload.github_url = ghUrl;
        payload.live_url =
          formData.live_url?.trim() || formData.demo_url?.trim() || null;
      } else if (selectedCategory === 'hackathons') {
        payload.name = formData.name?.trim() || formData.event_name?.trim();
        payload.organizer = formData.organizer?.trim() || 'Independent';
        payload.year = formData.year
          ? parseInt(formData.year, 10)
          : new Date().getFullYear();
        payload.position = formData.position?.trim() || 'participant';
        payload.prize_amount = formData.prize_amount
          ? parseFloat(formData.prize_amount)
          : null;
      } else if (selectedCategory === 'internships') {
        payload.company = formData.company?.trim() || formData.company_name?.trim();
        payload.role = formData.role?.trim();
        payload.duration_months = formData.duration_months
          ? parseInt(formData.duration_months, 10)
          : 3;
        payload.stipend_monthly = formData.stipend_monthly
          ? parseFloat(formData.stipend_monthly)
          : null;
      } else if (selectedCategory === 'publications') {
        payload.title = formData.title?.trim();
        payload.journal_or_conference = formData.journal_or_conference?.trim();
        payload.year = formData.year
          ? parseInt(formData.year, 10)
          : new Date().getFullYear();
        payload.doi_url =
          formData.doi_url?.trim() || formData.doi_or_url?.trim() || null;
        payload.impact_factor = formData.impact_factor
          ? parseFloat(formData.impact_factor)
          : null;
      } else if (selectedCategory === 'certifications') {
        payload.title = formData.title?.trim();
        payload.issuer = formData.issuer?.trim();
        payload.issue_date = formData.issue_date?.trim() || null;
        payload.expiry_date = formData.expiry_date?.trim() || null;
        payload.credential_url = formData.credential_url?.trim() || null;
      } else if (selectedCategory === 'mooc-courses') {
        payload.course_name = formData.course_name?.trim();
        payload.platform = formData.platform?.trim();
        payload.duration_hours = formData.duration_hours
          ? parseInt(formData.duration_hours, 10)
          : 40;
        payload.completion_date = formData.completion_date?.trim() || null;
        payload.certificate_url = formData.certificate_url?.trim() || null;
      } else if (selectedCategory === 'workshops') {
        payload.name = formData.name?.trim() || formData.title?.trim();
        payload.role = formData.role?.trim() || 'attendee';
        payload.date = formData.date?.trim() || formData.attended_date?.trim() || null;
      } else if (selectedCategory === 'leadership') {
        payload.club_or_org =
          formData.club_or_org?.trim() || formData.organization?.trim();
        payload.role = formData.role?.trim() || formData.position?.trim();
        payload.start_date = formData.start_date?.trim() || null;
        payload.end_date = formData.end_date?.trim() || null;
        payload.description = formData.description?.trim() || null;
      }

      // Attach document metadata if uploaded
      if (documentUpload) {
        payload.document_path = documentUpload.document_path;
        payload.document_hash = documentUpload.document_hash;
        payload.document_mime_type = documentUpload.mime_type;
      }

      await apiClient.post(`/students/me/${selectedCategory}`, payload);
      success(`${getCategoryTitle()} recorded and queued for verification!`);
      setFormData({});
      setDocumentUpload(null);
      onAdded();
      onClose();
    } catch (err: unknown) {
      const axiosErr = err as {
        response?: { data?: { detail?: string | Array<{ msg: string }> } };
      };
      let msg = 'Failed to add achievement.';
      if (typeof axiosErr.response?.data?.detail === 'string') {
        msg = axiosErr.response.data.detail;
      } else if (Array.isArray(axiosErr.response?.data?.detail)) {
        msg = axiosErr.response.data.detail.map((d) => d.msg).join(', ');
      }
      error(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleBackdropClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (e.target === e.currentTarget && !isLoading) {
      onClose();
    }
  };

  return (
    <div
      onClick={handleBackdropClick}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs overscroll-contain animate-in fade-in"
      role="dialog"
      aria-modal="true"
      aria-labelledby="add-achievement-modal-title"
    >
      <div
        className="w-full max-w-lg rounded-xl border border-hairline bg-surface p-6 shadow-level-2 max-h-[90vh] overflow-y-auto overscroll-contain"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between pb-4 border-b border-hairline">
          <div>
            <div className="flex items-center space-x-2">
              <h3
                id="add-achievement-modal-title"
                className="text-lg font-bold tracking-heading-3 text-ink"
              >
                Add {getCategoryTitle()}
              </h3>
              {isEvaluatedCategory && (
                <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold bg-primary/10 text-primary">
                  <Sparkles className="h-3 w-3 mr-1" />
                  AI Verified
                </span>
              )}
            </div>
            <p className="text-xs text-ink-muted mt-0.5">
              Submit details and verifiable proof for automated evaluation.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isLoading}
            className="text-ink-muted hover:text-ink p-1 rounded-md transition-colors cursor-pointer"
            aria-label="Close dialog"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {allowCategorySelect && (
            <div>
              <label
                htmlFor="achievement-category-select"
                className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow"
              >
                Achievement Category
              </label>
              <select
                id="achievement-category-select"
                name="category"
                value={selectedCategory}
                disabled={isLoading}
                onChange={(e) =>
                  handleCategoryChange(e.target.value as AchievementCategory)
                }
                className="w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-sm text-ink focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary disabled:bg-canvas-soft disabled:text-ink-muted"
              >
                {CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          {selectedCategory === 'certifications' && (
            <>
              <Input
                label="Certification Title"
                name="title"
                required
                placeholder="e.g. AWS Certified Solutions Architect"
                value={formData.title || ''}
                onChange={handleChange}
              />
              <Input
                label="Issuing Organization"
                name="issuer"
                required
                placeholder="e.g. Amazon Web Services"
                value={formData.issuer || ''}
                onChange={handleChange}
              />
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Issue Date"
                  type="date"
                  name="issue_date"
                  required
                  value={formData.issue_date || ''}
                  onChange={handleChange}
                />
                <Input
                  label="Expiry Date (optional)"
                  type="date"
                  name="expiry_date"
                  value={formData.expiry_date || ''}
                  onChange={handleChange}
                />
              </div>
              <Input
                label="Credential Verification URL"
                type="url"
                name="credential_url"
                placeholder="https://aws.amazon.com/verify/..."
                value={formData.credential_url || ''}
                onChange={handleChange}
              />

              <DocumentDropzone
                label="Official Certificate Proof"
                description="Upload Certificate PDF or image for automated OCR name validation."
                uploadedFileName={documentUpload?.file_name}
                onUploadSuccess={(data) => setDocumentUpload(data)}
                onRemove={() => setDocumentUpload(null)}
                disabled={isLoading}
              />
            </>
          )}

          {selectedCategory === 'mooc-courses' && (
            <>
              <Input
                label="Course Name"
                name="course_name"
                required
                placeholder="e.g. Deep Learning Specialization"
                value={formData.course_name || ''}
                onChange={handleChange}
              />
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Platform / Provider"
                  name="platform"
                  required
                  placeholder="e.g. Coursera / edX / NPTEL"
                  value={formData.platform || ''}
                  onChange={handleChange}
                />
                <Input
                  label="Duration (Hours)"
                  type="number"
                  name="duration_hours"
                  placeholder="40"
                  value={formData.duration_hours || ''}
                  onChange={handleChange}
                />
              </div>
              <Input
                label="Completion Date"
                type="date"
                name="completion_date"
                required
                value={formData.completion_date || ''}
                onChange={handleChange}
              />
              <Input
                label="Certificate URL"
                type="url"
                name="certificate_url"
                placeholder="https://coursera.org/verify/..."
                value={formData.certificate_url || ''}
                onChange={handleChange}
              />
            </>
          )}

          {selectedCategory === 'hackathons' && (
            <>
              <Input
                label="Hackathon / Event Name"
                name="name"
                required
                placeholder="e.g. Smart India Hackathon 2026"
                value={formData.name || ''}
                onChange={handleChange}
              />
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Organizing Body"
                  name="organizer"
                  placeholder="e.g. AICTE / Major League Hacking"
                  value={formData.organizer || ''}
                  onChange={handleChange}
                />
                <Input
                  label="Year"
                  type="number"
                  name="year"
                  placeholder={CURRENT_YEAR.toString()}
                  value={formData.year || ''}
                  onChange={handleChange}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Position / Standing"
                  name="position"
                  placeholder="e.g. 1st Place / Finalist / Participant"
                  value={formData.position || ''}
                  onChange={handleChange}
                />
                <Input
                  label="Prize Amount (₹ / $)"
                  type="number"
                  name="prize_amount"
                  placeholder="e.g. 50000"
                  value={formData.prize_amount || ''}
                  onChange={handleChange}
                />
              </div>

              <DocumentDropzone
                label="Hackathon Certificate / Proof"
                description="Upload participation or winning certificate PDF/PNG."
                uploadedFileName={documentUpload?.file_name}
                onUploadSuccess={(data) => setDocumentUpload(data)}
                onRemove={() => setDocumentUpload(null)}
                disabled={isLoading}
              />
            </>
          )}

          {selectedCategory === 'projects' && (
            <>
              <div className="flex items-start gap-2.5 rounded-lg border border-primary/20 bg-primary/5 p-3 text-xs text-ink-secondary">
                <FileText className="h-4 w-4 text-primary shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold text-ink">
                    README.md is mandatory for project review
                  </p>
                  <p className="text-[11px] text-ink-muted mt-0.5">
                    Pick a connected GitHub repository or paste a public URL. AI will
                    read your README and top source files to grade and auto-fill title,
                    description, and tech stack.
                  </p>
                </div>
              </div>

              {reposLoading ? (
                <div className="py-4 text-center text-xs text-ink-muted border border-hairline rounded-lg bg-canvas-soft">
                  Loading your GitHub repositories...
                </div>
              ) : githubConnected && githubRepos.length > 0 && !useManualRepoUrl ? (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="block text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow">
                      Select GitHub Repository
                      {githubUsername ? ` (@${githubUsername})` : ''}
                    </label>
                    <button
                      type="button"
                      onClick={() => setUseManualRepoUrl(true)}
                      className="text-[11px] font-medium text-primary hover:underline cursor-pointer"
                    >
                      Enter URL manually
                    </button>
                  </div>

                  {githubRepos.length > 5 && (
                    <div className="relative">
                      <Search className="h-3.5 w-3.5 text-ink-muted absolute left-2.5 top-2.5" />
                      <input
                        type="text"
                        placeholder="Filter repositories by name or language..."
                        value={repoSearch}
                        onChange={(e) => setRepoSearch(e.target.value)}
                        className="w-full rounded-xs border border-hairline bg-surface pl-8 pr-3 py-1.5 text-xs text-ink placeholder:text-ink-faint focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                      />
                    </div>
                  )}

                  <div className="max-h-52 overflow-y-auto overscroll-contain space-y-1.5 pr-1">
                    {githubRepos
                      .filter((r) => {
                        const q = repoSearch.trim().toLowerCase();
                        if (!q) return true;
                        return (
                          r.name.toLowerCase().includes(q) ||
                          (r.language || '').toLowerCase().includes(q) ||
                          (r.description || '').toLowerCase().includes(q)
                        );
                      })
                      .map((repo) => {
                        const alreadyAdded = existingRepoKeys.has(
                          parseCanonicalRepoKey(repo.html_url)
                        );
                        const isSelected =
                          parseCanonicalRepoKey(formData.github_url) ===
                          parseCanonicalRepoKey(repo.html_url);
                        const isBlocked = repo.private || alreadyAdded;
                        const techTokens = [
                          ...(repo.language ? [repo.language] : []),
                          ...(repo.topics || []),
                        ].slice(0, 8);

                        return (
                          <button
                            key={repo.id}
                            type="button"
                            disabled={isBlocked}
                            title={
                              alreadyAdded
                                ? 'Already added to your portfolio'
                                : repo.private
                                  ? 'Private repositories cannot be inspected'
                                  : undefined
                            }
                            onClick={() => {
                              setFormData((prev) => ({
                                ...prev,
                                github_url: repo.html_url,
                                title: repo.name,
                                description: repo.description || '',
                                tech_stack: techTokens.join(', '),
                                live_url: repo.homepage || prev.live_url || '',
                              }));
                            }}
                            className={`w-full text-left p-2.5 rounded-lg border transition-colors duration-150 ${
                              isBlocked
                                ? 'border-hairline bg-canvas-soft opacity-60 cursor-not-allowed'
                                : isSelected
                                  ? 'border-primary bg-primary/5 ring-1 ring-primary cursor-pointer'
                                  : 'border-hairline bg-surface hover:border-hairline-strong hover:bg-canvas-soft cursor-pointer'
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="flex items-center gap-1.5 text-xs font-semibold text-ink truncate">
                                <GitBranch className="h-3.5 w-3.5 text-primary shrink-0" />
                                <span className="truncate">{repo.name}</span>
                              </span>
                              <div className="flex items-center gap-1.5 shrink-0 text-[10px]">
                                {repo.private && (
                                  <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-canvas-soft border border-hairline text-ink-muted">
                                    <Lock className="h-2.5 w-2.5" />
                                    Private
                                  </span>
                                )}
                                {alreadyAdded && (
                                  <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-700 font-semibold">
                                    Added
                                  </span>
                                )}
                                {repo.language && (
                                  <span className="px-1.5 py-0.5 rounded bg-canvas-soft text-ink-secondary font-medium">
                                    {repo.language}
                                  </span>
                                )}
                                {repo.stargazers_count > 0 && (
                                  <span className="inline-flex items-center gap-0.5 text-ink-muted">
                                    <Star className="h-2.5 w-2.5" />
                                    {repo.stargazers_count}
                                  </span>
                                )}
                                {isSelected && (
                                  <Check className="h-3.5 w-3.5 text-primary" />
                                )}
                              </div>
                            </div>
                            {repo.description && (
                              <p className="text-[11px] text-ink-muted mt-1 line-clamp-1">
                                {repo.description}
                              </p>
                            )}
                          </button>
                        );
                      })}
                  </div>
                </div>
              ) : (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow">
                      GitHub Repository
                    </span>
                    {githubConnected && githubRepos.length > 0 && (
                      <button
                        type="button"
                        onClick={() => setUseManualRepoUrl(false)}
                        className="text-[11px] font-medium text-primary hover:underline cursor-pointer"
                      >
                        Pick from connected GitHub
                      </button>
                    )}
                  </div>
                  <Input
                    label="GitHub Repository URL"
                    type="url"
                    name="github_url"
                    required
                    placeholder="https://github.com/username/repository"
                    value={formData.github_url || formData.repo_url || ''}
                    onChange={handleChange}
                  />
                  {!githubConnected && (
                    <p className="text-[11px] text-ink-muted">
                      Tip: Connect your GitHub account in the Connected Platforms tab to
                      pick repositories in one click.
                    </p>
                  )}
                </div>
              )}

              <Input
                label="Live Demo URL (Optional)"
                type="url"
                name="live_url"
                placeholder="https://demo.app.com (leave blank if none)"
                value={formData.live_url || formData.demo_url || ''}
                onChange={handleChange}
              />

              <div className="border-t border-hairline pt-2">
                <button
                  type="button"
                  onClick={() => setShowProjectOverrides((prev) => !prev)}
                  className="flex items-center justify-between w-full text-xs font-medium text-ink-secondary hover:text-ink py-1 cursor-pointer"
                >
                  <span>
                    Optional: Override title, description, or tech stack (AI auto-fills
                    from README)
                  </span>
                  {showProjectOverrides ? (
                    <ChevronUp className="h-4 w-4" />
                  ) : (
                    <ChevronDown className="h-4 w-4" />
                  )}
                </button>

                {showProjectOverrides && (
                  <div className="mt-3 space-y-3">
                    <Input
                      label="Project Title (auto-derived if blank)"
                      name="title"
                      placeholder="Auto-extracted from repository"
                      value={formData.title || ''}
                      onChange={handleChange}
                    />
                    <div>
                      <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow">
                        Description (AI extracts from README if blank)
                      </label>
                      <textarea
                        name="description"
                        rows={2}
                        className="w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-sm text-ink placeholder:text-ink-faint focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                        placeholder="Leave blank to let AI summarize from README and source files..."
                        value={formData.description || ''}
                        onChange={handleChange}
                      />
                    </div>
                    <Input
                      label="Tech Stack (comma-separated, AI detects if blank)"
                      name="tech_stack"
                      placeholder="e.g. Python, FastAPI, Redis, React"
                      value={formData.tech_stack || ''}
                      onChange={handleChange}
                    />
                  </div>
                )}
              </div>
            </>
          )}

          {selectedCategory === 'publications' && (
            <>
              <Input
                label="Paper / Article Title"
                name="title"
                required
                placeholder="e.g. Low-Latency Ranking on High-Throughput Streams"
                value={formData.title || ''}
                onChange={handleChange}
              />
              <Input
                label="Journal or Conference"
                name="journal_or_conference"
                required
                placeholder="e.g. IEEE Transactions on Knowledge & Data Engineering"
                value={formData.journal_or_conference || ''}
                onChange={handleChange}
              />
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Publication Year"
                  type="number"
                  name="year"
                  placeholder={CURRENT_YEAR.toString()}
                  value={formData.year || ''}
                  onChange={handleChange}
                />
                <Input
                  label="Impact Factor (optional)"
                  type="number"
                  step="0.01"
                  name="impact_factor"
                  placeholder="e.g. 4.5"
                  value={formData.impact_factor || ''}
                  onChange={handleChange}
                />
              </div>
              <Input
                label="DOI or Paper Link"
                type="url"
                name="doi_url"
                placeholder="https://doi.org/10.1109/..."
                value={formData.doi_url || formData.doi_or_url || ''}
                onChange={handleChange}
              />
            </>
          )}

          {selectedCategory === 'internships' && (
            <>
              <Input
                label="Company / Organization"
                name="company"
                required
                placeholder="e.g. Google / Microsoft / Razorpay"
                value={formData.company || formData.company_name || ''}
                onChange={handleChange}
              />
              <Input
                label="Role / Title"
                name="role"
                required
                placeholder="e.g. Software Engineering Intern"
                value={formData.role || ''}
                onChange={handleChange}
              />
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Duration (Months)"
                  type="number"
                  name="duration_months"
                  placeholder="3"
                  value={formData.duration_months || ''}
                  onChange={handleChange}
                />
                <Input
                  label="Monthly Stipend (₹ / $ optional)"
                  type="number"
                  name="stipend_monthly"
                  placeholder="e.g. 50000"
                  value={formData.stipend_monthly || ''}
                  onChange={handleChange}
                />
              </div>

              <DocumentDropzone
                label="Internship Offer / Experience Letter"
                description="Upload official company offer or completion letter PDF."
                uploadedFileName={documentUpload?.file_name}
                onUploadSuccess={(data) => setDocumentUpload(data)}
                onRemove={() => setDocumentUpload(null)}
                disabled={isLoading}
              />
            </>
          )}

          {selectedCategory === 'workshops' && (
            <>
              <Input
                label="Workshop Name"
                name="name"
                required
                placeholder="e.g. Hands-on Cloud Native Kubernetes"
                value={formData.name || ''}
                onChange={handleChange}
              />
              <Input
                label="Role"
                name="role"
                placeholder="e.g. Attendee / Speaker / Organizer"
                value={formData.role || ''}
                onChange={handleChange}
              />
              <Input
                label="Date"
                type="date"
                name="date"
                value={formData.date || ''}
                onChange={handleChange}
              />
            </>
          )}

          {selectedCategory === 'leadership' && (
            <>
              <Input
                label="Club or Organization"
                name="club_or_org"
                required
                placeholder="e.g. Google Developer Student Clubs (GDSC)"
                value={formData.club_or_org || ''}
                onChange={handleChange}
              />
              <Input
                label="Role / Position"
                name="role"
                required
                placeholder="e.g. Technical Lead / Lead Organizer"
                value={formData.role || ''}
                onChange={handleChange}
              />
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Start Date"
                  type="date"
                  name="start_date"
                  value={formData.start_date || ''}
                  onChange={handleChange}
                />
                <Input
                  label="End Date (optional)"
                  type="date"
                  name="end_date"
                  value={formData.end_date || ''}
                  onChange={handleChange}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow">
                  Description / Responsibilities
                </label>
                <textarea
                  name="description"
                  rows={2}
                  className="w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-sm text-ink placeholder:text-ink-faint focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  placeholder="Key contributions and initiatives led..."
                  value={formData.description || ''}
                  onChange={handleChange}
                />
              </div>
            </>
          )}

          <div className="flex items-center justify-end space-x-2.5 pt-4 border-t border-hairline">
            <Button
              type="button"
              variant="ghost"
              onClick={onClose}
              disabled={isLoading}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={isLoading}>
              <Plus className="h-4 w-4 mr-1.5" />
              Submit Achievement
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
};
