import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import {
  Sliders,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Save,
  RotateCcw,
} from 'lucide-react';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Input } from '../ui/Input';
import type { ScoringWeight } from '../../types';

const CATEGORY_METADATA: Record<
  string,
  { label: string; description: string; step: number; color: string }
> = {
  cgpa: {
    label: 'Academic Performance (CGPA)',
    description: 'Degree grade point average normalized on a 0-10 linear scale.',
    step: 1,
    color: 'bg-primary',
  },
  projects: {
    label: 'Technical Projects',
    description: 'Full-stack software projects, open repos, and deployed demos.',
    step: 1,
    color: 'bg-sticker-teal',
  },
  hackathons: {
    label: 'Competitive Hackathons',
    description: 'Hackathon wins (1st, 2nd, 3rd) and finalist presentations.',
    step: 1,
    color: 'bg-sticker-orange',
  },
  certifications: {
    label: 'Industry Certifications',
    description: 'Accredited certificates (AWS, Google, Microsoft, Cisco, Meta).',
    step: 1,
    color: 'bg-sticker-sky',
  },
  internships: {
    label: 'Internships & Experience',
    description:
      'Industry work duration, stipend validation, and practical experience.',
    step: 1,
    color: 'bg-sticker-indigo',
  },
  github: {
    label: 'GitHub Engineering',
    description: 'Open source repositories, star ratings, and merged pull requests.',
    step: 1,
    color: 'bg-ink',
  },
  leetcode: {
    label: 'LeetCode Problem Solving',
    description: 'Algorithmic problem counts (Easy, Med, Hard) & contest ratings.',
    step: 1,
    color: 'bg-sticker-orange',
  },
  publications: {
    label: 'Academic Publications',
    description: 'Peer-reviewed conference proceedings, journal papers, and DOIs.',
    step: 1,
    color: 'bg-sticker-purple',
  },
  moocs_workshops: {
    label: 'MOOCs, Workshops & Leadership',
    description: 'Course completion certificates, technical workshops, and club roles.',
    step: 1,
    color: 'bg-sticker-green',
  },
};

export const ScoringFormulaTab: React.FC = () => {
  const { success, error, info } = useToast();
  const [activeFormula, setActiveFormula] = useState<ScoringWeight | null>(null);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [notes, setNotes] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isRecomputing, setIsRecomputing] = useState(false);

  const fetchActiveFormula = useCallback(async () => {
    try {
      setIsLoading(true);
      const res = await apiClient.get<ScoringWeight>('/scoring/weights/active');
      setActiveFormula(res.data);
      setWeights(res.data.weights);
      setNotes(`Formula revision v${res.data.version + 1}`);
    } catch {
      error('Failed to load scoring formula.');
    } finally {
      setIsLoading(false);
    }
  }, [error]);

  useEffect(() => {
    fetchActiveFormula();
  }, [fetchActiveFormula]);

  const totalSum = Object.values(weights).reduce(
    (sum, val) => sum + (Number(val) || 0),
    0
  );
  const isValidTotal = Math.abs(totalSum - 100.0) < 0.05;

  const handleSliderChange = (category: string, value: number) => {
    setWeights((prev) => ({
      ...prev,
      [category]: value,
    }));
  };

  const handleResetToBaseline = () => {
    if (!activeFormula) return;
    setWeights(activeFormula.weights);
    info('Weights reset to active database version.');
  };

  const handleSaveFormula = async () => {
    if (!isValidTotal) {
      error(`Weights must sum to exactly 100%. Current sum: ${totalSum.toFixed(1)}%`);
      return;
    }

    try {
      setIsSaving(true);
      const res = await apiClient.post<ScoringWeight>('/scoring/weights', {
        weights,
        notes: notes.trim() || 'Admin formula adjustment',
      });
      setActiveFormula(res.data);
      setNotes(`Formula revision v${res.data.version + 1}`);
      success(`Formula v${res.data.version} activated! Student scores recalculated.`);
    } catch (err: unknown) {
      const detail = axios.isAxiosError(err)
        ? (err.response?.data?.detail as string | undefined)
        : undefined;
      error(detail || 'Failed to save formula.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleRecomputeAll = async () => {
    try {
      setIsRecomputing(true);
      const res = await apiClient.post('/scoring/recompute-all');
      success(res.data?.message || 'Recalculated all student composite scores.');
    } catch {
      error('Failed to recalculate directory scores.');
    } finally {
      setIsRecomputing(false);
    }
  };

  if (isLoading && !activeFormula) {
    return (
      <div className="flex h-64 items-center justify-center text-ink-muted text-sm">
        <div className="h-5 w-5 animate-spin rounded-full border-2 border-primary border-t-transparent mr-2"></div>
        Loading scoring formula...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Banner & Total Meter */}
      <div className="rounded-xl border border-hairline bg-surface p-6 shadow-level-1">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-6 border-b border-hairline gap-4">
          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-xl font-bold tracking-heading-2 text-ink flex items-center gap-2">
                <Sliders className="h-5 w-5 text-primary" />
                Dynamic Scoring Weight Distribution
              </h2>
              {activeFormula && (
                <Badge variant="sky">Active v{activeFormula.version}</Badge>
              )}
            </div>
            <p className="text-xs text-ink-muted mt-1">
              Adjust the weight percentage assigned to each dimension. Total sum must
              strictly equal 100%.
            </p>
          </div>

          {/* Live Total Indicator */}
          <div
            className={`rounded-xl px-5 py-3 border flex items-center gap-3 transition-colors ${
              isValidTotal
                ? 'bg-sticker-green/10 border-sticker-green/40 text-sticker-green'
                : 'bg-sticker-orange/10 border-sticker-orange/40 text-sticker-orange'
            }`}
          >
            {isValidTotal ? (
              <CheckCircle2 className="h-6 w-6 shrink-0" />
            ) : (
              <AlertCircle className="h-6 w-6 shrink-0" />
            )}
            <div>
              <span className="text-[10px] uppercase font-bold tracking-wider block">
                {isValidTotal ? 'Formula Valid' : 'Invalid Total'}
              </span>
              <span className="text-2xl font-bold font-mono">
                {totalSum.toFixed(1)}%
                <span className="text-xs font-normal opacity-80 ml-1">/ 100%</span>
              </span>
            </div>
          </div>
        </div>

        {/* Sliders Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-6">
          {Object.entries(CATEGORY_METADATA).map(([catKey, meta]) => {
            const currentVal = weights[catKey] ?? 0;
            return (
              <div
                key={catKey}
                className="p-4 rounded-lg bg-canvas-soft border border-hairline flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-ink text-sm">{meta.label}</span>
                    <span className="font-mono font-bold text-sm text-ink bg-surface px-2 py-0.5 rounded border border-hairline">
                      {currentVal}%
                    </span>
                  </div>
                  <p className="text-xs text-ink-muted mt-1">{meta.description}</p>
                </div>

                <div className="mt-4 flex items-center space-x-3">
                  <input
                    type="range"
                    min="0"
                    max="50"
                    step={meta.step}
                    value={currentVal}
                    onChange={(e) => handleSliderChange(catKey, Number(e.target.value))}
                    className="w-full accent-primary h-2 bg-surface rounded-lg cursor-pointer border border-hairline"
                  />
                  <input
                    type="number"
                    min="0"
                    max="100"
                    value={currentVal}
                    onChange={(e) => handleSliderChange(catKey, Number(e.target.value))}
                    className="w-16 rounded border border-hairline bg-surface px-2 py-1 text-center font-mono text-xs text-ink font-semibold"
                  />
                </div>
              </div>
            );
          })}
        </div>

        {/* Controls & Audit Log */}
        <div className="mt-8 pt-6 border-t border-hairline flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="w-full sm:w-1/2">
            <Input
              label="Formula Revision Audit Note"
              placeholder="e.g., Increased Technical Projects to 20%"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>

          <div className="flex items-center space-x-3 w-full sm:w-auto justify-end">
            <Button variant="utility" size="sm" onClick={handleResetToBaseline}>
              <RotateCcw className="h-4 w-4 mr-1.5" />
              Reset
            </Button>

            <Button
              variant="utility"
              size="sm"
              onClick={handleRecomputeAll}
              disabled={isRecomputing}
            >
              <RefreshCw
                className={`h-4 w-4 mr-1.5 ${isRecomputing ? 'animate-spin' : ''}`}
              />
              Recompute Scores
            </Button>

            <Button
              variant="primary"
              size="sm"
              onClick={handleSaveFormula}
              disabled={!isValidTotal || isSaving}
            >
              <Save className="h-4 w-4 mr-1.5" />
              {isSaving ? 'Saving...' : 'Save & Apply Formula'}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};
