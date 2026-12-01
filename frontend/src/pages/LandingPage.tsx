import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Shield,
  Database,
  Cpu,
  Sparkles,
  Trophy,
  Code,
  GraduationCap,
} from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { checkHealth, checkDbHealth } from '../api/client';
import { useAuth } from '../context/AuthContext';

export const LandingPage: React.FC = () => {
  const { user } = useAuth();
  const [apiHealth, setApiHealth] = useState<{
    status: string;
    environment?: string;
  } | null>(null);
  const [dbHealth, setDbHealth] = useState<{
    status: string;
    database?: string;
  } | null>(null);

  useEffect(() => {
    checkHealth()
      .then((data) => setApiHealth(data))
      .catch(() => setApiHealth({ status: 'offline' }));

    checkDbHealth()
      .then((data) => setDbHealth(data))
      .catch(() => setDbHealth({ status: 'unhealthy' }));
  }, []);

  const envValue = (import.meta.env.VITE_ENVIRONMENT || '').trim().toLowerCase();
  const isProduction =
    (apiHealth?.environment || envValue).trim().toLowerCase() === 'production';

  return (
    <div className="min-h-screen bg-canvas-soft">
      {/* Notion Signature "Night" Hero Band */}
      <section className="relative overflow-hidden bg-secondary text-white py-20 px-4 sm:px-6 lg:px-8">
        {/* Subtle decorative sticker constellations */}
        <div className="absolute top-8 left-1/4 opacity-25 pointer-events-none">
          <Badge variant="sky">🎓 AWS Certified</Badge>
        </div>
        <div className="absolute top-20 right-1/4 opacity-25 pointer-events-none">
          <Badge variant="orange">🏆 1st Place Hackathon</Badge>
        </div>
        <div className="absolute bottom-10 left-1/3 opacity-25 pointer-events-none">
          <Badge variant="teal">🚀 Open Source Contributor</Badge>
        </div>

        <div className="relative mx-auto max-w-4xl text-center">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-xs text-white/90 mb-6 backdrop-blur-xs">
            <Sparkles className="h-3.5 w-3.5 text-sticker-pink" />
            <span>
              {isProduction
                ? 'StudentRank • Verified Academic Achievement Platform'
                : 'Sprint 2 Preview • Notion Design System & Live Backend'}
            </span>
          </div>

          <h1 className="text-4xl sm:text-6xl font-bold tracking-display-1 text-white leading-tight">
            The Multi-Dimensional Student Leaderboard
          </h1>

          <p className="mt-6 text-lg sm:text-xl text-white/80 max-w-2xl mx-auto leading-relaxed">
            A real-time ranking engine evaluating CGPA, technical certifications,
            hackathon podiums, research publications, and GitHub contributions.
          </p>

          <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3">
            <Link to="/leaderboard">
              <Button
                variant="primary"
                size="lg"
                className="w-full sm:w-auto bg-amber-500 hover:bg-amber-600 border-amber-600 text-ink font-bold shadow-md"
              >
                <Trophy className="mr-2 h-4 w-4 fill-current" />
                View Live Leaderboard
              </Button>
            </Link>
            {user ? (
              <Link to={user.role === 'admin' ? '/admin' : '/student'}>
                <Button variant="secondary" size="lg" className="w-full sm:w-auto">
                  Go to {user.role === 'admin' ? 'Admin Dashboard' : 'Student Portal'}
                  <ArrowRight className="ml-2 h-4 w-4" />
                </Button>
              </Link>
            ) : (
              <>
                <Link to="/register">
                  <Button variant="secondary" size="lg" className="w-full sm:w-auto">
                    Register as Student
                    <ArrowRight className="ml-2 h-4 w-4" />
                  </Button>
                </Link>
                <Link to="/login">
                  <Button variant="secondary" size="lg" className="w-full sm:w-auto">
                    Sign In
                  </Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </section>

      {/* Live System Connectivity Monitor */}
      <section className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8 -mt-8 relative z-10">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="p-4 rounded-xl border border-hairline bg-surface shadow-level-1 flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="p-2.5 rounded-lg bg-canvas-soft border border-hairline">
                <Cpu className="h-5 w-5 text-primary" />
              </div>
              <div>
                <p className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow">
                  FastAPI Backend
                </p>
                <p className="text-sm font-bold text-ink mt-0.5">
                  {apiHealth?.status === 'ok' ? 'Online • 0.1.0' : 'Connecting...'}
                </p>
              </div>
            </div>
            <div
              className={`h-2.5 w-2.5 rounded-full ${apiHealth?.status === 'ok' ? 'bg-sticker-green animate-pulse' : 'bg-red-400'}`}
            />
          </div>

          <div className="p-4 rounded-xl border border-hairline bg-surface shadow-level-1 flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="p-2.5 rounded-lg bg-canvas-soft border border-hairline">
                <Database className="h-5 w-5 text-sticker-green" />
              </div>
              <div>
                <p className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow">
                  PostgreSQL 16
                </p>
                <p className="text-sm font-bold text-ink mt-0.5">
                  {dbHealth?.status === 'ok' ? 'Connected (AsyncPG)' : 'Connecting...'}
                </p>
              </div>
            </div>
            <div
              className={`h-2.5 w-2.5 rounded-full ${dbHealth?.status === 'ok' ? 'bg-sticker-green animate-pulse' : 'bg-red-400'}`}
            />
          </div>

          <div className="p-4 rounded-xl border border-hairline bg-surface shadow-level-1 flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="p-2.5 rounded-lg bg-canvas-soft border border-hairline">
                <Shield className="h-5 w-5 text-secondary" />
              </div>
              <div>
                <p className="text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow">
                  Leaderboard Policy
                </p>
                <p className="text-sm font-bold text-ink mt-0.5">
                  Admin Verification Gate
                </p>
              </div>
            </div>
            <Badge variant="indigo">Enforced</Badge>
          </div>
        </div>
      </section>

      {/* Feature Pillar Cards */}
      <section className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8 py-16">
        <div className="text-center mb-12">
          <h2 className="text-3xl font-bold tracking-heading-1 text-ink">
            Complete Student Ecosystem
          </h2>
          <p className="mt-2 text-sm text-ink-muted max-w-xl mx-auto">
            Explore the multi-dimensional tracking dimensions and governance policies
            built directly into the system.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="p-6 rounded-xl border border-hairline bg-surface shadow-level-1">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-sticker-sky/15 text-primary mb-4">
              <GraduationCap className="h-5 w-5" />
            </div>
            <h3 className="text-base font-bold text-ink tracking-heading-3">
              Self-Service Student Hub
            </h3>
            <p className="mt-2 text-xs text-ink-muted leading-relaxed">
              Students record verified credentials across 8 dimensions: Certifications,
              MOOCs, Hackathons, Projects, Publications, Internships, Workshops, and
              Leadership.
            </p>
          </div>

          <div className="p-6 rounded-xl border border-hairline bg-surface shadow-level-1">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-sticker-orange/15 text-sticker-orange mb-4">
              <Trophy className="h-5 w-5" />
            </div>
            <h3 className="text-base font-bold text-ink tracking-heading-3">
              Dynamic Verification Gate
            </h3>
            <p className="mt-2 text-xs text-ink-muted leading-relaxed">
              New accounts default to unverified status until reviewed by
              administrators, preventing fraudulent claims from entering public
              rankings.
            </p>
          </div>

          <div className="p-6 rounded-xl border border-hairline bg-surface shadow-level-1">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-secondary/15 text-secondary mb-4">
              <Code className="h-5 w-5" />
            </div>
            <h3 className="text-base font-bold text-ink tracking-heading-3">
              GitHub Metrics Integration
            </h3>
            <p className="mt-2 text-xs text-ink-muted leading-relaxed">
              Students connect their GitHub profiles to sync contributions,
              repositories, and technical impact directly into their scoring profile.
            </p>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-hairline bg-canvas-soft py-10 px-4 sm:px-6 lg:px-8 text-center text-xs text-ink-muted">
        <p>
          © 2026 Student Leaderboard System • Built with FastAPI, PostgreSQL, Redis,
          React & Tailwind v4.
        </p>
      </footer>
    </div>
  );
};
