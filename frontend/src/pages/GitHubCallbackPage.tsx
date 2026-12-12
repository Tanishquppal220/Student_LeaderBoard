import { useEffect, useState, useRef } from 'react';
import axios from 'axios';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, AlertCircle, ArrowLeft } from 'lucide-react';
import { apiClient } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Button } from '../components/ui/Button';
import { GithubIcon } from '../components/ui/GithubIcon';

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
    const state = searchParams.get('state');
    const errorParam = searchParams.get('error');

    if (errorParam) {
      setStatus('error');
      setErrorMessage(
        searchParams.get('error_description') || 'GitHub authorization was denied.'
      );
      return;
    }

    if (!code || !state) {
      setStatus('error');
      setErrorMessage('Missing OAuth authorization code or state in callback.');
      return;
    }

    if (exchangeAttempted.current) return;
    exchangeAttempted.current = true;

    const exchangeCode = async () => {
      try {
        await apiClient.post('/platforms/github/callback', { code, state });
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
