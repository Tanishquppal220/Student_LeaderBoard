import React, { useState } from 'react';
import {
  Award,
  BookOpen,
  Trophy,
  Code2,
  FileText,
  Briefcase,
  Wrench,
  Users,
  Plus,
  Trash2,
  ExternalLink,
  Calendar,
} from 'lucide-react';
import type { StudentProfile } from '../../types';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import type { StickerVariant } from '../ui/Badge';
import { AddAchievementModal } from './AddAchievementModal';
import type { AchievementCategory } from './AddAchievementModal';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';

interface AchievementSectionProps {
  profile: StudentProfile;
  onRefresh: () => void;
}

interface TabConfig {
  key: AchievementCategory;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  variant: StickerVariant;
  count: number;
}

export const AchievementSection: React.FC<AchievementSectionProps> = ({
  profile,
  onRefresh,
}) => {
  const { success, error } = useToast();
  const [activeTab, setActiveTab] = useState<AchievementCategory>('certifications');
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const tabs: TabConfig[] = [
    {
      key: 'certifications',
      label: 'Certifications',
      icon: Award,
      variant: 'sky',
      count: profile.certifications?.length || 0,
    },
    {
      key: 'mooc-courses',
      label: 'MOOCs',
      icon: BookOpen,
      variant: 'purple',
      count: profile.mooc_courses?.length || 0,
    },
    {
      key: 'hackathons',
      label: 'Hackathons',
      icon: Trophy,
      variant: 'orange',
      count: profile.hackathons?.length || 0,
    },
    {
      key: 'projects',
      label: 'Projects',
      icon: Code2,
      variant: 'teal',
      count: profile.projects?.length || 0,
    },
    {
      key: 'publications',
      label: 'Publications',
      icon: FileText,
      variant: 'pink',
      count: profile.publications?.length || 0,
    },
    {
      key: 'internships',
      label: 'Internships',
      icon: Briefcase,
      variant: 'green',
      count: profile.internships?.length || 0,
    },
    {
      key: 'workshops',
      label: 'Workshops',
      icon: Wrench,
      variant: 'brown',
      count: profile.workshops?.length || 0,
    },
    {
      key: 'leadership',
      label: 'Leadership',
      icon: Users,
      variant: 'indigo',
      count: profile.leadership_roles?.length || 0,
    },
  ];

  const handleDelete = async (category: AchievementCategory, id: string) => {
    if (!window.confirm('Are you sure you want to delete this achievement record?')) {
      return;
    }

    setDeletingId(id);
    try {
      await apiClient.delete(`/students/me/${category}/${id}`);
      success('Achievement deleted successfully.');
      onRefresh();
    } catch {
      error('Failed to delete achievement.');
    } finally {
      setDeletingId(null);
    }
  };

  const renderActiveList = () => {
    switch (activeTab) {
      case 'certifications':
        if (!profile.certifications?.length)
          return renderEmptyState('No certifications added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.certifications.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 transition-all"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">{item.title}</h4>
                    <p className="text-xs text-ink-muted mt-0.5">{item.issuer}</p>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete('certifications', item.id)}
                    isLoading={deletingId === item.id}
                    title="Delete record"
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2.5">
                  <span className="flex items-center space-x-1">
                    <Calendar className="h-3.5 w-3.5" />
                    <span>Issued: {item.issue_date}</span>
                  </span>
                  {item.credential_url && (
                    <a
                      href={item.credential_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center space-x-1 text-primary hover:underline font-medium"
                    >
                      <span>Verify</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        );

      case 'mooc-courses':
        if (!profile.mooc_courses?.length)
          return renderEmptyState('No MOOC courses added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.mooc_courses.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 transition-all"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">
                      {item.course_name}
                    </h4>
                    <Badge variant="purple" className="mt-1">
                      {item.platform}
                    </Badge>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete('mooc-courses', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2.5">
                  <span>Completed: {item.completion_date}</span>
                  {item.certificate_url && (
                    <a
                      href={item.certificate_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center space-x-1 text-primary hover:underline font-medium"
                    >
                      <span>Certificate</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        );

      case 'hackathons':
        if (!profile.hackathons?.length)
          return renderEmptyState('No hackathons added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.hackathons.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 transition-all"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">
                      {item.event_name}
                    </h4>
                    <p className="text-xs text-ink-secondary mt-0.5">
                      Project: {item.project_title}
                    </p>
                    {item.position && (
                      <Badge variant="orange" className="mt-1.5">
                        {item.position}
                      </Badge>
                    )}
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete('hackathons', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                {item.project_url && (
                  <div className="mt-3 text-xs border-t border-hairline pt-2.5">
                    <a
                      href={item.project_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center space-x-1 text-primary hover:underline font-medium"
                    >
                      <span>View Submission</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                )}
              </div>
            ))}
          </div>
        );

      case 'projects':
        if (!profile.projects?.length)
          return renderEmptyState('No projects added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.projects.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface hover:shadow-level-1 transition-all"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">{item.title}</h4>
                    {item.description && (
                      <p className="text-xs text-ink-muted mt-1 line-clamp-2">
                        {item.description}
                      </p>
                    )}
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete('projects', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                {item.tech_stack && (
                  <p className="text-xs text-ink-secondary font-mono bg-canvas-soft p-1.5 rounded-xs mt-2.5">
                    {item.tech_stack}
                  </p>
                )}
                <div className="mt-3 flex items-center space-x-3 text-xs border-t border-hairline pt-2.5">
                  {item.repo_url && (
                    <a
                      href={item.repo_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary hover:underline font-medium flex items-center space-x-1"
                    >
                      <span>Source</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                  {item.demo_url && (
                    <a
                      href={item.demo_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary hover:underline font-medium flex items-center space-x-1"
                    >
                      <span>Live Demo</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        );

      case 'publications':
        if (!profile.publications?.length)
          return renderEmptyState('No publications added yet.');
        return (
          <div className="grid grid-cols-1 gap-3">
            {profile.publications.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface flex items-start justify-between"
              >
                <div>
                  <h4 className="font-semibold text-sm text-ink">{item.title}</h4>
                  <p className="text-xs text-ink-muted mt-0.5">
                    {item.journal_or_conference} • Published: {item.publication_date}
                  </p>
                  {item.doi_or_url && (
                    <a
                      href={item.doi_or_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-primary hover:underline font-medium flex items-center space-x-1 mt-2"
                    >
                      <span>DOI / Paper Link</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => handleDelete('publications', item.id)}
                  isLoading={deletingId === item.id}
                >
                  <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                </Button>
              </div>
            ))}
          </div>
        );

      case 'internships':
        if (!profile.internships?.length)
          return renderEmptyState('No internships added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.internships.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">
                      {item.company_name}
                    </h4>
                    <p className="text-xs text-ink-secondary">{item.role}</p>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete('internships', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2">
                  <span>
                    {item.start_date} to {item.end_date || 'Present'}
                  </span>
                  {item.certificate_url && (
                    <a
                      href={item.certificate_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary hover:underline flex items-center space-x-1 font-medium"
                    >
                      <span>Experience Letter</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        );

      case 'workshops':
        if (!profile.workshops?.length)
          return renderEmptyState('No workshops added yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.workshops.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">{item.title}</h4>
                    <p className="text-xs text-ink-muted">{item.organizer}</p>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete('workshops', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs text-ink-muted border-t border-hairline pt-2">
                  <span>Attended: {item.attended_date}</span>
                  {item.certificate_url && (
                    <a
                      href={item.certificate_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary hover:underline flex items-center space-x-1 font-medium"
                    >
                      <span>Proof</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        );

      case 'leadership':
        if (!profile.leadership_roles?.length)
          return renderEmptyState('No leadership roles recorded yet.');
        return (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.leadership_roles.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-lg border border-hairline bg-surface"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-ink">
                      {item.organization}
                    </h4>
                    <Badge variant="indigo" className="mt-1">
                      {item.position}
                    </Badge>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete('leadership', item.id)}
                    isLoading={deletingId === item.id}
                  >
                    <Trash2 className="h-4 w-4 text-ink-muted hover:text-red-500" />
                  </Button>
                </div>
                <div className="mt-3 text-xs text-ink-muted border-t border-hairline pt-2">
                  <span>
                    Tenure: {item.start_date} to {item.end_date || 'Present'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        );
    }
  };

  const renderEmptyState = (message: string) => (
    <div className="text-center py-12 px-4 rounded-xl border border-dashed border-hairline bg-surface">
      <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-canvas-soft text-ink-muted">
        <Plus className="h-5 w-5" />
      </div>
      <p className="mt-3 text-sm font-medium text-ink-secondary">{message}</p>
      <p className="mt-1 text-xs text-ink-muted">
        Add verified records to build your comprehensive student rank.
      </p>
      <Button
        variant="utility"
        size="sm"
        className="mt-4"
        onClick={() => setIsAddModalOpen(true)}
      >
        <Plus className="h-3.5 w-3.5 mr-1" />
        Add Record
      </Button>
    </div>
  );

  return (
    <div className="mt-8">
      {/* Category Tabs */}
      <div className="flex items-center space-x-1 overflow-x-auto pb-2 border-b border-hairline">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`flex items-center space-x-2 px-3 py-2 rounded-md text-xs font-medium transition-all shrink-0 ${
                isActive
                  ? 'bg-surface text-ink shadow-sm border border-hairline font-semibold'
                  : 'text-ink-secondary hover:text-ink hover:bg-surface/50'
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{tab.label}</span>
              <Badge variant={tab.variant} className="ml-1 px-1.5 py-0 text-[10px]">
                {tab.count}
              </Badge>
            </button>
          );
        })}
      </div>

      {/* Tab Header with Add Button */}
      <div className="flex items-center justify-between mt-6 mb-4">
        <div>
          <h3 className="text-base font-bold tracking-heading-3 text-ink">
            {tabs.find((t) => t.key === activeTab)?.label} Portfolio
          </h3>
          <p className="text-xs text-ink-muted">
            All submitted items are reviewed by administrators prior to final public
            leaderboard display.
          </p>
        </div>
        <Button variant="primary" size="sm" onClick={() => setIsAddModalOpen(true)}>
          <Plus className="h-4 w-4 mr-1" />
          Add Entry
        </Button>
      </div>

      {/* Tab Content */}
      {renderActiveList()}

      {/* Add Modal */}
      <AddAchievementModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        category={activeTab}
        onAdded={onRefresh}
      />
    </div>
  );
};
