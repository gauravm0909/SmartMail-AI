import { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';

export function GoogleAuthCallbackPage() {
  const [params] = useSearchParams();
  const { completeOAuthToken } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  useEffect(() => {
    const token = params.get('token');
    if (!token) {
      showToast('error', 'Authentication failed', 'Missing token in OAuth callback.');
      navigate('/login', { replace: true });
      return;
    }

    void completeOAuthToken(token)
      .then(() => {
        showToast('success', 'Signed in with Google', 'Welcome to SmartMail AI.');
        navigate('/dashboard', { replace: true });
      })
      .catch(() => {
        showToast('error', 'Authentication failed', 'Unable to verify session token.');
        navigate('/login', { replace: true });
      });
  }, [params, completeOAuthToken, showToast, navigate]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 dark:bg-zinc-950">
      <p className="text-sm text-slate-500 dark:text-zinc-400">Completing Google Sign-In...</p>
    </div>
  );
}
