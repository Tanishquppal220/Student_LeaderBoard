import React, { useEffect, useState, useRef } from 'react';
import axios from 'axios';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, AlertCircle, ArrowLeft } from 'lucide-react';
import { apiClient } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Button } from '../components/ui/Button';

const GithubIcon: React.FC<{ className?: string }> = ({ className = 'h-8 w-8' }) => (
  <svg className={className} viewBox="0 0 24 24" fill="currentColor">
    <path
      fillRule="evenodd"
      clipRule="evenodd"
      d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"
    />
  </svg>
);

export const GitHubCallbackPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { refreshProfile } = useAuth();
  const { success, error } = useToast();

  const [status, setStatus] = useState<'exchanging' | 'success' | 'error'>(
    'exchanging'
  );
  const [errorMessage, setErrorMessage] = useState<string>('');
  const exchangeAttempted = useRef(false);

  useEffect(() => {
    const code = searchParams.get('code');
    const errorParam = searchParams.get('error');

    if (errorParam) {
      setStatus('error');
      setErrorMessage(
        searchParams.get('error_description') || 'GitHub authorization was denied.'
      );
      return;
    }

    if (!code) {
      setStatus('error');
      setErrorMessage('Missing OAuth authorization code in callback.');
      return;
    }

    if (exchangeAttempted.current) return;
    exchangeAttempted.current = true;

    const exchangeCode = async () => {
      try {
        await apiClient.post('/platforms/github/callback', { code });
        setStatus('success');
        success('GitHub account connected and verified!');
        await refreshProfile();
        setTimeout(() => {
          navigate('/student/platforms');
        }, 1500);
      } catch (err: unknown) {
        setStatus('error');
        const detail = axios.isAxiosError(err)
          ? (err.response?.data?.detail as string | undefined)
          : undefined;
        const msg = detail || 'Failed to exchange authorization code.';
        setErrorMessage(msg);
        error(msg);
      }
    };

    exchangeCode();
  }, [searchParams, navigate, refreshProfile, success, error]);

  return (
    <div className="flex min-h-full items-center justify-center bg-canvas-soft px-4 py-12">
      <div className="w-full max-w-md rounded-xl border border-hairline bg-surface p-8 shadow-level-2 text-center">
        <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-canvas-soft border border-hairline mb-6">
          <GithubIcon className="h-8 w-8 text-ink" />
        </div>

        {status === 'exchanging' && (
          <div>
            <div className="mx-auto mb-4 h-6 w-6 animate-spin rounded-full border-2 border-primary border-t-transparent"></div>
            <h2 className="text-xl font-bold tracking-heading-2 text-ink">
              Connecting GitHub...
            </h2>
            <p className="mt-2 text-sm text-ink-muted">
              Exchanging authorization code and evaluating repository metrics...
            </p>
          </div>
        )}

        {status === 'success' && (
          <div>
            <div className="mx-auto mb-4 flex h-8 w-8 items-center justify-center rounded-full bg-sticker-green/20 text-sticker-green">
              <CheckCircle2 className="h-6 w-6" />
            </div>
            <h2 className="text-xl font-bold tracking-heading-2 text-ink">
              GitHub Connected!
            </h2>
            <p className="mt-2 text-sm text-ink-muted">
              Your open-source metrics and contributions have been verified. Redirecting
              to your dashboard...
            </p>
          </div>
        )}

        {status === 'error' && (
          <div>
            <div className="mx-auto mb-4 flex h-8 w-8 items-center justify-center rounded-full bg-sticker-orange/20 text-sticker-orange">
              <AlertCircle className="h-6 w-6" />
            </div>
            <h2 className="text-xl font-bold tracking-heading-2 text-ink">
              Connection Failed
            </h2>
            <p className="mt-2 text-sm text-sticker-orange font-medium bg-canvas-soft p-3 rounded-lg border border-hairline text-left">
              {errorMessage}
            </p>
            <div className="mt-6">
              <Button
                variant="utility"
                className="w-full"
                onClick={() => navigate('/student/platforms')}
              >
                <ArrowLeft className="h-4 w-4 mr-2" />
                Return to Connected Platforms
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
