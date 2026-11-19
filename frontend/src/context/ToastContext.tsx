import { createContext, useContext, useState, useCallback } from 'react';
import type { ReactNode } from 'react';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';

export type ToastType = 'success' | 'error' | 'info';

export interface Toast {
  id: string;
  message: string;
  type: ToastType;
}

interface ToastContextType {
  showToast: (message: string, type?: ToastType) => void;
  success: (message: string) => void;
  error: (message: string) => void;
  info: (message: string) => void;
}

const ToastContext = createContext<ToastContextType | undefined>(undefined);

export const ToastProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<Toast[]>([]);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (message: string, type: ToastType = 'info') => {
      const id = Math.random().toString(36).substring(2, 9);
      setToasts((prev) => [...prev, { id, message, type }]);

      setTimeout(() => {
        removeToast(id);
      }, 4000);
    },
    [removeToast]
  );

  const success = useCallback(
    (message: string) => showToast(message, 'success'),
    [showToast]
  );
  const error = useCallback(
    (message: string) => showToast(message, 'error'),
    [showToast]
  );
  const info = useCallback(
    (message: string) => showToast(message, 'info'),
    [showToast]
  );

  return (
    <ToastContext.Provider value={{ showToast, success, error, info }}>
      {children}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col space-y-2 max-w-sm w-full pointer-events-none">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`pointer-events-auto flex items-center justify-between p-3.5 rounded-lg border border-hairline bg-surface shadow-level-2 transition-all transform duration-200 animate-in fade-in slide-in-from-bottom-2 ${
              t.type === 'success'
                ? 'border-sticker-green/40'
                : t.type === 'error'
                  ? 'border-red-300'
                  : 'border-hairline'
            }`}
          >
            <div className="flex items-center space-x-2.5">
              {t.type === 'success' && (
                <CheckCircle2 className="h-4 w-4 text-sticker-green shrink-0" />
              )}
              {t.type === 'error' && (
                <AlertCircle className="h-4 w-4 text-red-500 shrink-0" />
              )}
              {t.type === 'info' && <Info className="h-4 w-4 text-primary shrink-0" />}
              <span className="text-sm font-medium text-ink">{t.message}</span>
            </div>
            <button
              onClick={() => removeToast(t.id)}
              className="ml-3 text-ink-muted hover:text-ink transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export const useToast = () => {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used within a ToastProvider');
  }
  return context;
};
