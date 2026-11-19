import React, { useEffect, useState } from 'react';
import { X, CheckCircle, Clock, ExternalLink, Shield } from 'lucide-react';
import { apiClient } from '../../api/client';
import type { StudentProfile } from '../../types';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { useToast } from '../../context/ToastContext';

interface StudentInspectionModalProps {
  studentId: string | null;
  onClose: () => void;
  onStatusChanged: () => void;
}

export const StudentInspectionModal: React.FC<StudentInspectionModalProps> = ({
  studentId,
  onClose,
  onStatusChanged,
}) => {
  const { success, error } = useToast();
  const [student, setStudent] = useState<StudentProfile | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isToggling, setIsToggling] = useState(false);

  useEffect(() => {
    if (!studentId) return;

    setIsLoading(true);
    apiClient
      .get<StudentProfile>(`/admin/students/${studentId}`)
      .then((res) => setStudent(res.data))
      .catch(() => error('Failed to fetch student details.'))
      .finally(() => setIsLoading(false));
  }, [studentId, error]);

  if (!studentId) return null;

  const handleToggleVerification = async () => {
    if (!student) return;

    setIsToggling(true);
    try {
      const nextStatus = !student.is_verified;
      await apiClient.patch(`/admin/students/${student.id}/verify`, {
        is_verified: nextStatus,
      });
      setStudent((prev) => (prev ? { ...prev, is_verified: nextStatus } : null));
      success(`Student marked as ${nextStatus ? 'Verified' : 'Unverified'}.`);
      onStatusChanged();
    } catch {
      error('Failed to update verification status.');
    } finally {
      setIsToggling(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs animate-in fade-in">
      <div className="w-full max-w-3xl rounded-xl border border-hairline bg-surface p-6 shadow-level-2 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between pb-4 border-b border-hairline">
          <div className="flex items-center space-x-2.5">
            <Shield className="h-5 w-5 text-secondary" />
            <h3 className="text-lg font-bold tracking-heading-3 text-ink">
              Student Achievement Audit & Verification
            </h3>
          </div>
          <button onClick={onClose} className="text-ink-muted hover:text-ink">
            <X className="h-5 w-5" />
          </button>
        </div>

        {isLoading ? (
          <div className="flex justify-center py-12">
            <div className="h-6 w-6 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
          </div>
        ) : student ? (
          <div className="mt-5 space-y-6">
            {/* Header info */}
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-4 rounded-lg bg-canvas-soft border border-hairline">
              <div>
                <h4 className="text-base font-bold text-ink">{student.name}</h4>
                <p className="text-xs text-ink-muted mt-0.5">
                  Reg No:{' '}
                  <span className="font-mono text-ink-secondary font-semibold">
                    {student.registration_number || student.roll_number}
                  </span>{' '}
                  • Program:{' '}
                  <span className="font-semibold text-ink">
                    {student.program || 'BTech'}
                  </span>{' '}
                  • Branch:{' '}
                  <span className="font-semibold text-ink">{student.branch}</span> •
                  Batch:{' '}
                  <span className="font-semibold text-ink">
                    {student.batch || '2028'}
                  </span>{' '}
                  • CGPA: {student.cgpa.toFixed(2)}
                </p>
                <div className="flex flex-wrap gap-3 mt-1.5 text-xs font-mono">
                  {student.github_username && (
                    <span className="text-primary">
                      GitHub: @{student.github_username} (
                      {student.github_score?.toFixed(1) || 0} pts)
                    </span>
                  )}
                  {student.leetcode_username && (
                    <span className="text-sticker-orange">
                      LeetCode: @{student.leetcode_username} (
                      {(student.leetcode_score || 0).toFixed(1)} pts)
                    </span>
                  )}
                </div>
              </div>

              <div className="flex items-center space-x-3">
                {student.is_verified ? (
                  <Badge variant="green">
                    <CheckCircle className="h-3 w-3 mr-1 inline" />
                    Verified
                  </Badge>
                ) : (
                  <Badge variant="orange">
                    <Clock className="h-3 w-3 mr-1 inline" />
                    Pending Verification
                  </Badge>
                )}

                <Button
                  variant={student.is_verified ? 'danger' : 'primary'}
                  size="sm"
                  onClick={handleToggleVerification}
                  isLoading={isToggling}
                >
                  {student.is_verified ? 'Revoke Verification' : 'Approve & Verify'}
                </Button>
              </div>
            </div>

            {/* Achievement Auditing Sections */}
            <div className="space-y-4">
              <h4 className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow">
                Submitted Sub-Resources ({student.certifications?.length || 0} Certs,{' '}
                {student.mooc_courses?.length || 0} MOOCs,{' '}
                {student.hackathons?.length || 0} Hacks, {student.projects?.length || 0}{' '}
                Projects)
              </h4>

              {/* Certifications */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  🎓 Certifications ({student.certifications?.length || 0})
                </span>
                {student.certifications?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.certifications.map((c) => (
                      <li
                        key={c.id}
                        className="flex items-center justify-between p-2 rounded bg-canvas-soft"
                      >
                        <span>
                          <strong>{c.title}</strong> — {c.issuer} ({c.issue_date})
                        </span>
                        {c.credential_url && (
                          <a
                            href={c.credential_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-primary hover:underline flex items-center space-x-1"
                          >
                            <span>Proof</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No certifications submitted.</p>
                )}
              </div>

              {/* MOOC Courses */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  💻 MOOC Courses ({student.mooc_courses?.length || 0})
                </span>
                {student.mooc_courses?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.mooc_courses.map((m) => (
                      <li
                        key={m.id}
                        className="flex items-center justify-between p-2 rounded bg-canvas-soft"
                      >
                        <span>
                          <strong>{m.course_name}</strong> — {m.platform} (
                          {m.completion_date})
                        </span>
                        {m.certificate_url && (
                          <a
                            href={m.certificate_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-primary hover:underline flex items-center space-x-1"
                          >
                            <span>Certificate</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No MOOC courses submitted.</p>
                )}
              </div>

              {/* Hackathons */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  🏆 Hackathons ({student.hackathons?.length || 0})
                </span>
                {student.hackathons?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.hackathons.map((h) => (
                      <li
                        key={h.id}
                        className="flex items-center justify-between p-2 rounded bg-canvas-soft"
                      >
                        <span>
                          <strong>{h.event_name}</strong>: {h.project_title}{' '}
                          {h.position && `(${h.position})`}
                        </span>
                        {h.project_url && (
                          <a
                            href={h.project_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-primary hover:underline flex items-center space-x-1"
                          >
                            <span>Link</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No hackathons submitted.</p>
                )}
              </div>

              {/* Projects */}
              <div className="border border-hairline rounded-lg p-3.5 bg-surface">
                <span className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow block mb-2">
                  🚀 Projects ({student.projects?.length || 0})
                </span>
                {student.projects?.length ? (
                  <ul className="space-y-2 text-xs">
                    {student.projects.map((p) => (
                      <li
                        key={p.id}
                        className="flex items-center justify-between p-2 rounded bg-canvas-soft"
                      >
                        <span>
                          <strong>{p.title}</strong> — {p.tech_stack || 'No stack'}
                        </span>
                        <div className="flex space-x-2">
                          {p.repo_url && (
                            <a
                              href={p.repo_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-primary hover:underline"
                            >
                              Repo
                            </a>
                          )}
                          {p.demo_url && (
                            <a
                              href={p.demo_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-primary hover:underline"
                            >
                              Demo
                            </a>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-muted">No projects submitted.</p>
                )}
              </div>
            </div>
          </div>
        ) : null}

        <div className="flex justify-end pt-5 border-t border-hairline mt-6">
          <Button variant="utility" onClick={onClose}>
            Close Inspector
          </Button>
        </div>
      </div>
    </div>
  );
};
