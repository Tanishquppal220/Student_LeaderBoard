import React, { useState, useEffect } from 'react';
import axios from 'axios';
import {
  Code2,
  RefreshCw,
  ExternalLink,
  CheckCircle,
  Unlink,
  AlertTriangle,
  Sparkles,
  Clock,
  X,
} from 'lucide-react';
import { apiClient } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';
import { Input } from '../ui/Input';
import type { ConnectedAccount } from '../../types';

const GithubIcon: React.FC<{ className?: string }> = ({ className = 'h-5 w-5' }) => (
  <svg className={className} viewBox="0 0 24 24" fill="currentColor">
    <path
      fillRule="evenodd"
      clipRule="evenodd"
      d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
    />
  </svg>
);

interface ConnectedPlatformsSectionProps {
  onScoreUpdated: () => void;
  compact?: boolean;
}

export const ConnectedPlatformsSection: React.FC<ConnectedPlatformsSectionProps> = ({
  onScoreUpdated,
  compact = false,
}) => {
  const { studentProfile } = useAuth();
  const { success, error, info } = useToast();
  const [accounts, setAccounts] = useState<ConnectedAccount[]>([]);

  // LeetCode Connect Modal
  const [isLeetCodeModalOpen, setIsLeetCodeModalOpen] = useState(false);
  const [leetCodeUsername, setLeetCodeUsername] = useState('');
  const [isSubmittingLeetCode, setIsSubmittingLeetCode] = useState(false);

  // OAuth Error / Configuration Help Modal
  const [isOAuthHelpOpen, setIsOAuthHelpOpen] = useState(false);
  const [oauthHelpMessage, setOauthHelpMessage] = useState('');

  // Sync state tracking per platform
  const [syncingPlatform, setSyncingPlatform] = useState<string | null>(null);

  const fetchAccounts = async () => {
    try {
      const res = await apiClient.get<ConnectedAccount[]>('/platforms/accounts');
      setAccounts(res.data);
    } catch (err: unknown) {
      console.error('Failed to load connected platforms:', err);
    }
  };

  useEffect(() => {
    fetchAccounts();
  }, []);

  const getAccount = (platform: string) =>
    accounts.find((a) => a.platform.toLowerCase() === platform.toLowerCase());

  // Handle GitHub OAuth initiation
  const handleConnectGitHub = async () => {
    try {
      const res = await apiClient.get('/platforms/github/authorize');
      if (res.data?.authorization_url) {
        window.location.href = res.data.authorization_url;
      }
    } catch (err: unknown) {
      if (axios.isAxiosError(err) && err.response?.status === 503) {
        setOauthHelpMessage(
          (err.response?.data?.detail as string) ||
            'GitHub OAuth is not configured. Please add GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET to the root .env file.'
        );
        setIsOAuthHelpOpen(true);
      } else {
        const detail = axios.isAxiosError(err)
          ? (err.response?.data?.detail as string | undefined)
          : undefined;
        error(detail || 'Failed to start GitHub authorization.');
      }
    }
  };

  // Handle LeetCode handle connection
  const handleConnectLeetCode = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!leetCodeUsername.trim()) return;

    try {
      setIsSubmittingLeetCode(true);
      await apiClient.post('/platforms/leetcode/connect', {
        username: leetCodeUsername.trim(),
      });
      success(`LeetCode profile @${leetCodeUsername.trim()} connected!`);
      setIsLeetCodeModalOpen(false);
      setLeetCodeUsername('');
      await fetchAccounts();
      onScoreUpdated();
    } catch (err: unknown) {
      const detail = axios.isAxiosError(err)
        ? (err.response?.data?.detail as string | undefined)
        : undefined;
      error(detail || 'Failed to connect LeetCode profile.');
    } finally {
      setIsSubmittingLeetCode(false);
    }
  };

  // Handle on-demand sync
  const handleSyncPlatform = async (platform: string) => {
    try {
      setSyncingPlatform(platform);
      await apiClient.post(`/platforms/${platform}/sync`);
      success(`${platform.toUpperCase()} metrics synchronized!`);
      await fetchAccounts();
      onScoreUpdated();
    } catch (err: unknown) {
      if (axios.isAxiosError(err) && err.response?.status === 429) {
        info(
          (err.response.data?.detail as string) ||
            'Sync cooldown active (max 1 sync per hour).'
        );
      } else {
        const detail = axios.isAxiosError(err)
          ? (err.response?.data?.detail as string | undefined)
          : undefined;
        error(detail || `Failed to sync ${platform}.`);
      }
    } finally {
      setSyncingPlatform(null);
    }
  };

  // Handle disconnect
  const handleDisconnect = async (platform: string) => {
    if (
      !window.confirm(`Are you sure you want to disconnect ${platform.toUpperCase()}?`)
    )
      return;

    try {
      await apiClient.delete(`/platforms/${platform}`);
      info(`${platform.toUpperCase()} disconnected.`);
      await fetchAccounts();
      onScoreUpdated();
    } catch {
      error(`Failed to disconnect ${platform}.`);
    }
  };

  const ghAccount = getAccount('github');
  const lcAccount = getAccount('leetcode');
  const profileGithubUsername = studentProfile?.github_username?.trim() || null;

  return (
    <div
      className={
        compact
          ? 'rounded-lg border border-hairline bg-surface p-5 sm:p-6'
          : 'rounded-xl border border-hairline bg-surface p-6 sm:p-8 shadow-level-1'
      }
    >
      <div
        className={`flex flex-col sm:flex-row sm:items-center justify-between border-b border-hairline gap-2 ${
          compact ? 'pb-3.5' : 'pb-4'
        }`}
      >
        <div>
          <h2
            className={`font-semibold text-ink flex items-center gap-2 ${
              compact ? 'text-base' : 'text-xl font-bold tracking-heading-2'
            }`}
          >
            <Sparkles
              className={`${compact ? 'h-4 w-4' : 'h-5 w-5'} text-sticker-green`}
            />
            {compact ? 'Connected platforms' : 'Connected Coding Platforms'}
          </h2>
          {!compact && (
            <p className="text-xs text-ink-muted mt-0.5">
              Link third-party engineering platforms to autonomously compute verified
              portfolio metrics.
            </p>
          )}
        </div>
      </div>

      <div
        className={
          compact
            ? 'grid grid-cols-1 md:grid-cols-2 gap-3.5 mt-4'
            : 'grid grid-cols-1 md:grid-cols-2 gap-4 mt-6'
        }
      >
        {/* --- 1. GitHub Card --- */}
        <div
          className={`rounded-lg border border-hairline bg-canvas-soft flex flex-col justify-between ${
            compact ? 'p-4' : 'p-5'
          }`}
        >
          <div>
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-surface border border-hairline text-ink">
                  <GithubIcon className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="font-bold text-ink flex items-center gap-1.5">
                    GitHub
                    {ghAccount?.is_verified && (
                      <CheckCircle className="h-3.5 w-3.5 text-sticker-green" />
                    )}
                  </h3>
                  <p className="text-xs text-ink-muted">
                    Open Source & Git Engineering
                  </p>
                </div>
              </div>
              {ghAccount ? (
                <Badge variant="green">Connected</Badge>
              ) : profileGithubUsername ? (
                <Badge variant="orange">Username Linked</Badge>
              ) : (
                <Badge variant="default">Disconnected</Badge>
              )}
            </div>

            {ghAccount ? (
              <div className="mt-4 pt-4 border-t border-hairline">
                <div className="flex items-center justify-between">
                  <a
                    href={ghAccount.profile_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-mono text-sm font-semibold text-primary hover:underline flex items-center gap-1"
                  >
                    @{ghAccount.username}
                    <ExternalLink className="h-3 w-3" />
                  </a>
                  <div className="text-right">
                    <span className="text-xs text-ink-muted block">
                      Normalized Score
                    </span>
                    <span className="font-bold text-ink">
                      {ghAccount.score.toFixed(1)} / 100
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mt-3 text-center">
                  <div className="p-2 rounded bg-surface border border-hairline">
                    <span className="text-[10px] uppercase font-semibold text-ink-muted block">
                      Code Repos
                    </span>
                    <span className="font-mono font-bold text-sm text-ink">
                      {ghAccount.metrics.substantive_repos ??
                        ghAccount.metrics.public_repos ??
                        0}
                    </span>
                  </div>
                  <div className="p-2 rounded bg-surface border border-hairline">
                    <span className="text-[10px] uppercase font-semibold text-ink-muted block">
                      External PRs
                    </span>
                    <span className="font-mono font-bold text-sm text-ink">
                      {ghAccount.metrics.external_merged_prs ??
                        ghAccount.metrics.merged_prs ??
                        0}
                    </span>
                  </div>
                  <div className="p-2 rounded bg-surface border border-hairline">
                    <span className="text-[10px] uppercase font-semibold text-ink-muted block">
                      Active Weeks
                    </span>
                    <span className="font-mono font-bold text-sm text-ink">
                      {ghAccount.metrics.active_weeks ?? 0}
                    </span>
                  </div>
                  <div className="p-2 rounded bg-surface border border-hairline">
                    <span className="text-[10px] uppercase font-semibold text-ink-muted block">
                      Stars
                    </span>
                    <span className="font-mono font-bold text-sm text-ink">
                      {ghAccount.metrics.total_stars ?? 0}
                    </span>
                  </div>
                </div>

                {ghAccount.last_synced_at && (
                  <p className="mt-3 text-[11px] text-ink-muted flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    Last synced:{' '}
                    {new Date(ghAccount.last_synced_at).toLocaleDateString()} at{' '}
                    {new Date(ghAccount.last_synced_at).toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </p>
                )}
              </div>
            ) : profileGithubUsername ? (
              <div className="mt-4 pt-3 border-t border-hairline space-y-2">
                <a
                  href={`https://github.com/${profileGithubUsername}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-mono text-sm font-semibold text-primary hover:underline inline-flex items-center gap-1"
                >
                  @{profileGithubUsername}
                  <ExternalLink className="h-3 w-3" />
                </a>
                <p className="text-xs text-ink-muted">
                  Profile username linked (unverified). Connect via GitHub OAuth to
                  verify ownership and earn GitHub Engineering points.
                </p>
              </div>
            ) : (
              <p className="mt-4 text-xs text-ink-muted">
                Authorize via GitHub OAuth to track public repositories, star ratings,
                and pull requests with 5,000 req/hr rate limits.
              </p>
            )}
          </div>

          <div className="mt-5 pt-3 border-t border-hairline flex items-center justify-between">
            {ghAccount ? (
              <>
                <Button
                  variant="utility"
                  size="sm"
                  onClick={() => handleSyncPlatform('github')}
                  disabled={syncingPlatform === 'github'}
                >
                  <RefreshCw
                    className={`h-3.5 w-3.5 mr-1.5 ${
                      syncingPlatform === 'github' ? 'animate-spin' : ''
                    }`}
                  />
                  Sync Now
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-sticker-orange hover:bg-sticker-orange/10"
                  onClick={() => handleDisconnect('github')}
                >
                  <Unlink className="h-3.5 w-3.5 mr-1.5" />
                  Disconnect
                </Button>
              </>
            ) : (
              <Button
                variant="primary"
                size="sm"
                className="w-full"
                onClick={handleConnectGitHub}
              >
                <GithubIcon className="h-3.5 w-3.5 mr-1.5" />
                {profileGithubUsername ? 'Verify via OAuth' : 'Connect with GitHub'}
              </Button>
            )}
          </div>
        </div>

        {/* --- 2. LeetCode Card --- */}
        <div
          className={`rounded-lg border border-hairline bg-canvas-soft flex flex-col justify-between ${
            compact ? 'p-4' : 'p-5'
          }`}
        >
          <div>
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-surface border border-hairline text-sticker-orange font-bold text-sm">
                  LC
                </div>
                <div>
                  <h3 className="font-bold text-ink flex items-center gap-1.5">
                    LeetCode
                    {lcAccount?.is_verified && (
                      <CheckCircle className="h-3.5 w-3.5 text-sticker-green" />
                    )}
                  </h3>
                  <p className="text-xs text-ink-muted">Algorithms & Problem Solving</p>
                </div>
              </div>
              {lcAccount ? (
                <Badge variant="green">Connected</Badge>
              ) : (
                <Badge variant="default">Disconnected</Badge>
              )}
            </div>

            {lcAccount ? (
              <div className="mt-4 pt-4 border-t border-hairline">
                <div className="flex items-center justify-between">
                  <a
                    href={lcAccount.profile_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-mono text-sm font-semibold text-primary hover:underline flex items-center gap-1"
                  >
                    @{lcAccount.username}
                    <ExternalLink className="h-3 w-3" />
                  </a>
                  <div className="text-right">
                    <span className="text-xs text-ink-muted block">
                      Normalized Score
                    </span>
                    <span className="font-bold text-ink">
                      {lcAccount.score.toFixed(1)} / 100
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-4 gap-1.5 mt-3 text-center">
                  <div className="p-2 rounded bg-surface border border-hairline">
                    <span className="text-[10px] uppercase font-semibold text-sticker-green block">
                      Easy
                    </span>
                    <span className="font-mono font-bold text-xs text-ink">
                      {lcAccount.metrics.easy_solved ?? 0}
                    </span>
                  </div>
                  <div className="p-2 rounded bg-surface border border-hairline">
                    <span className="text-[10px] uppercase font-semibold text-sticker-orange block">
                      Med
                    </span>
                    <span className="font-mono font-bold text-xs text-ink">
                      {lcAccount.metrics.medium_solved ?? 0}
                    </span>
                  </div>
                  <div className="p-2 rounded bg-surface border border-hairline">
                    <span className="text-[10px] uppercase font-semibold text-sticker-pink block">
                      Hard
                    </span>
                    <span className="font-mono font-bold text-xs text-ink">
                      {lcAccount.metrics.hard_solved ?? 0}
                    </span>
                  </div>
                  <div className="p-2 rounded bg-surface border border-hairline">
                    <span className="text-[10px] uppercase font-semibold text-ink-muted block">
                      Rating
                    </span>
                    <span className="font-mono font-bold text-xs text-ink">
                      {typeof lcAccount.metrics.contest_rating === 'number'
                        ? Math.round(lcAccount.metrics.contest_rating)
                        : '—'}
                    </span>
                  </div>
                </div>

                {lcAccount.last_synced_at && (
                  <p className="mt-3 text-[11px] text-ink-muted flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    Last synced:{' '}
                    {new Date(lcAccount.last_synced_at).toLocaleDateString()} at{' '}
                    {new Date(lcAccount.last_synced_at).toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </p>
                )}
              </div>
            ) : (
              <p className="mt-4 text-xs text-ink-muted">
                Link your LeetCode handle to evaluate verified algorithmic problem
                counts and contest performance.
              </p>
            )}
          </div>

          <div className="mt-5 pt-3 border-t border-hairline flex items-center justify-between">
            {lcAccount ? (
              <>
                <Button
                  variant="utility"
                  size="sm"
                  onClick={() => handleSyncPlatform('leetcode')}
                  disabled={syncingPlatform === 'leetcode'}
                >
                  <RefreshCw
                    className={`h-3.5 w-3.5 mr-1.5 ${
                      syncingPlatform === 'leetcode' ? 'animate-spin' : ''
                    }`}
                  />
                  Sync Now
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-sticker-orange hover:bg-sticker-orange/10"
                  onClick={() => handleDisconnect('leetcode')}
                >
                  <Unlink className="h-3.5 w-3.5 mr-1.5" />
                  Disconnect
                </Button>
              </>
            ) : (
              <Button
                variant="primary"
                size="sm"
                className="w-full"
                onClick={() => setIsLeetCodeModalOpen(true)}
              >
                <Code2 className="h-3.5 w-3.5 mr-1.5" />
                Connect LeetCode
              </Button>
            )}
          </div>
        </div>
      </div>

      {/* --- Upcoming Platforms Note --- */}
      {!compact && (
        <p className="mt-5 pt-4 border-t border-hairline text-xs text-ink-muted">
          Upcoming platform integrations: Codeforces and CodeChef support coming soon.
        </p>
      )}

      {/* LeetCode Connect Modal Overlay */}
      {isLeetCodeModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md rounded-xl border border-hairline bg-surface p-6 shadow-level-2">
            <div className="flex items-center justify-between pb-4 border-b border-hairline">
              <h3 className="text-lg font-bold tracking-heading-3 text-ink">
                Connect LeetCode Profile
              </h3>
              <button
                onClick={() => setIsLeetCodeModalOpen(false)}
                className="text-ink-muted hover:text-ink cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleConnectLeetCode} className="mt-5 space-y-4">
              <p className="text-xs text-ink-muted">
                Enter your public LeetCode handle. We will query LeetCode's public
                GraphQL API to fetch your solved problem counts and contest rating.
              </p>

              <Input
                label="LeetCode Username"
                placeholder="e.g. neal_wu or your_username"
                value={leetCodeUsername}
                onChange={(e) => setLeetCodeUsername(e.target.value)}
                required
                autoFocus
              />

              <div className="flex justify-end space-x-2 pt-4">
                <Button
                  type="button"
                  variant="utility"
                  onClick={() => setIsLeetCodeModalOpen(false)}
                  disabled={isSubmittingLeetCode}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  disabled={isSubmittingLeetCode || !leetCodeUsername.trim()}
                >
                  {isSubmittingLeetCode ? 'Connecting...' : 'Connect Handle'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* OAuth Configuration Help Modal Overlay */}
      {isOAuthHelpOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md rounded-xl border border-hairline bg-surface p-6 shadow-level-2">
            <div className="flex items-center justify-between pb-4 border-b border-hairline">
              <h3 className="text-lg font-bold tracking-heading-3 text-ink">
                GitHub OAuth Setup Required
              </h3>
              <button
                onClick={() => setIsOAuthHelpOpen(false)}
                className="text-ink-muted hover:text-ink cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-5 space-y-4">
              <div className="p-3 bg-sticker-orange/10 border border-sticker-orange/30 rounded-lg text-xs text-sticker-orange flex items-start gap-2">
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                <div>
                  <span className="font-bold">OAuth credentials missing:</span>
                  <p className="mt-0.5">{oauthHelpMessage}</p>
                </div>
              </div>

              <div className="text-xs text-ink space-y-2">
                <p className="font-semibold text-ink">How to enable GitHub OAuth:</p>
                <ol className="list-decimal pl-4 space-y-1 text-ink-muted">
                  <li>
                    Go to GitHub:{' '}
                    <strong>
                      Settings &gt; Developer settings &gt; OAuth Apps &gt; New OAuth
                      App
                    </strong>
                    .
                  </li>
                  <li>
                    Set Callback URL to:{' '}
                    <code className="bg-canvas-soft px-1.5 py-0.5 rounded border border-hairline font-mono text-ink">
                      http://localhost:5173/auth/callback/github
                    </code>
                  </li>
                  <li>
                    Paste your <strong>Client ID</strong> and{' '}
                    <strong>Client Secret</strong> into the root{' '}
                    <code className="font-mono text-ink">.env</code> file:
                  </li>
                </ol>
                <pre className="p-2.5 rounded bg-canvas-soft border border-hairline font-mono text-[11px] text-ink overflow-x-auto">
                  {`GITHUB_CLIENT_ID=your_client_id_here
GITHUB_CLIENT_SECRET=your_client_secret_here`}
                </pre>
                <p className="text-ink-muted">
                  Then restart the backend container to apply the keys.
                </p>
              </div>

              <div className="flex justify-end pt-2">
                <Button variant="utility" onClick={() => setIsOAuthHelpOpen(false)}>
                  Got it
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
