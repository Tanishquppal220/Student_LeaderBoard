import React, { useState } from 'react';
import { X, Plus } from 'lucide-react';
import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';

export type AchievementCategory =
  | 'certifications'
  | 'mooc-courses'
  | 'hackathons'
  | 'projects'
  | 'publications'
  | 'internships'
  | 'workshops'
  | 'leadership';

interface AddAchievementModalProps {
  isOpen: boolean;
  onClose: () => void;
  category: AchievementCategory;
  onAdded: () => void;
}

export const AddAchievementModal: React.FC<AddAchievementModalProps> = ({
  isOpen,
  onClose,
  category,
  onAdded,
}) => {
  const { success, error } = useToast();
  const [isLoading, setIsLoading] = useState(false);
  const [formData, setFormData] = useState<Record<string, string>>({});

  if (!isOpen) return null;

  const handleChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>
  ) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const getCategoryTitle = () => {
    switch (category) {
      case 'certifications':
        return 'Certification';
      case 'mooc-courses':
        return 'MOOC Course';
      case 'hackathons':
        return 'Hackathon';
      case 'projects':
        return 'Project';
      case 'publications':
        return 'Research Publication';
      case 'internships':
        return 'Internship';
      case 'workshops':
        return 'Workshop';
      case 'leadership':
        return 'Leadership Role';
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);

    try {
      // Build payload and convert empty strings to null
      const payload: Record<string, unknown> = {};
      Object.entries(formData).forEach(([key, val]) => {
        payload[key] = val.trim() === '' ? null : val.trim();
      });

      await apiClient.post(`/students/me/${category}`, payload);
      success(`${getCategoryTitle()} recorded successfully!`);
      setFormData({});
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs animate-in fade-in">
      <div className="w-full max-w-lg rounded-xl border border-hairline bg-surface p-6 shadow-level-2 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between pb-4 border-b border-hairline">
          <div>
            <h3 className="text-lg font-bold tracking-heading-3 text-ink">
              Add {getCategoryTitle()}
            </h3>
            <p className="text-xs text-ink-muted">
              Record new credential with verifiable proof link.
            </p>
          </div>
          <button onClick={onClose} className="text-ink-muted hover:text-ink">
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {category === 'certifications' && (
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
            </>
          )}

          {category === 'mooc-courses' && (
            <>
              <Input
                label="Course Name"
                name="course_name"
                required
                placeholder="e.g. Deep Learning Specialization"
                value={formData.course_name || ''}
                onChange={handleChange}
              />
              <Input
                label="Platform / Provider"
                name="platform"
                required
                placeholder="e.g. Coursera / edX / NPTEL"
                value={formData.platform || ''}
                onChange={handleChange}
              />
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

          {category === 'hackathons' && (
            <>
              <Input
                label="Hackathon / Event Name"
                name="event_name"
                required
                placeholder="e.g. Smart India Hackathon 2026"
                value={formData.event_name || ''}
                onChange={handleChange}
              />
              <Input
                label="Project Title"
                name="project_title"
                required
                placeholder="e.g. AI Disaster Management Portal"
                value={formData.project_title || ''}
                onChange={handleChange}
              />
              <Input
                label="Position / Standing"
                name="position"
                placeholder="e.g. 1st Place / Finalist / Participant"
                value={formData.position || ''}
                onChange={handleChange}
              />
              <Input
                label="Devpost / Submission URL"
                type="url"
                name="project_url"
                placeholder="https://devpost.com/software/..."
                value={formData.project_url || ''}
                onChange={handleChange}
              />
            </>
          )}

          {category === 'projects' && (
            <>
              <Input
                label="Project Title"
                name="title"
                required
                placeholder="e.g. Distributed Task Orchestrator"
                value={formData.title || ''}
                onChange={handleChange}
              />
              <div>
                <label className="block text-xs font-semibold text-ink-secondary mb-1.5 uppercase tracking-eyebrow">
                  Description
                </label>
                <textarea
                  name="description"
                  rows={3}
                  className="w-full rounded-xs border border-hairline bg-surface px-3 py-1.5 text-sm text-ink placeholder:text-ink-faint focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
                  placeholder="Summary of architectural features, performance, scale..."
                  value={formData.description || ''}
                  onChange={handleChange}
                />
              </div>
              <Input
                label="Tech Stack"
                name="tech_stack"
                placeholder="e.g. Python, FastAPI, Redis, React, Docker"
                value={formData.tech_stack || ''}
                onChange={handleChange}
              />
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Repository URL"
                  type="url"
                  name="repo_url"
                  placeholder="https://github.com/..."
                  value={formData.repo_url || ''}
                  onChange={handleChange}
                />
                <Input
                  label="Live Demo URL"
                  type="url"
                  name="demo_url"
                  placeholder="https://demo.app.com"
                  value={formData.demo_url || ''}
                  onChange={handleChange}
                />
              </div>
            </>
          )}

          {category === 'publications' && (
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
              <Input
                label="Publication Date"
                type="date"
                name="publication_date"
                required
                value={formData.publication_date || ''}
                onChange={handleChange}
              />
              <Input
                label="DOI or Paper Link"
                type="url"
                name="doi_or_url"
                placeholder="https://doi.org/10.1109/..."
                value={formData.doi_or_url || ''}
                onChange={handleChange}
              />
            </>
          )}

          {category === 'internships' && (
            <>
              <Input
                label="Company / Organization"
                name="company_name"
                required
                placeholder="e.g. Google / Microsoft / Startup"
                value={formData.company_name || ''}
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
                  label="Start Date"
                  type="date"
                  name="start_date"
                  required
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
              <Input
                label="Experience Letter / Certificate URL"
                type="url"
                name="certificate_url"
                placeholder="https://drive.google.com/..."
                value={formData.certificate_url || ''}
                onChange={handleChange}
              />
            </>
          )}

          {category === 'workshops' && (
            <>
              <Input
                label="Workshop Title"
                name="title"
                required
                placeholder="e.g. Hands-on Cloud Native Kubernetes"
                value={formData.title || ''}
                onChange={handleChange}
              />
              <Input
                label="Organizing Body"
                name="organizer"
                required
                placeholder="e.g. ACM / IEEE Student Branch"
                value={formData.organizer || ''}
                onChange={handleChange}
              />
              <Input
                label="Attended Date"
                type="date"
                name="attended_date"
                required
                value={formData.attended_date || ''}
                onChange={handleChange}
              />
              <Input
                label="Certificate URL"
                type="url"
                name="certificate_url"
                placeholder="https://credential.net/..."
                value={formData.certificate_url || ''}
                onChange={handleChange}
              />
            </>
          )}

          {category === 'leadership' && (
            <>
              <Input
                label="Organization / Club / Chapter"
                name="organization"
                required
                placeholder="e.g. Developer Student Club (GDSC)"
                value={formData.organization || ''}
                onChange={handleChange}
              />
              <Input
                label="Position Held"
                name="position"
                required
                placeholder="e.g. Technical Lead / President"
                value={formData.position || ''}
                onChange={handleChange}
              />
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Start Date"
                  type="date"
                  name="start_date"
                  required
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
              Add Record
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
};
