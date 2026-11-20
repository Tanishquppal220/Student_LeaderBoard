import React, { useState, useRef } from 'react';
import { UploadCloud, FileCheck, X, Loader2, AlertCircle } from 'lucide-react';
import { apiClient } from '../../api/client';
import { useToast } from '../../context/ToastContext';

export interface UploadSuccessData {
  document_path: string;
  document_hash: string;
  mime_type: string;
  file_name: string;
  size_bytes: number;
}

interface DocumentDropzoneProps {
  label?: string;
  description?: string;
  onUploadSuccess: (data: UploadSuccessData) => void;
  onRemove: () => void;
  uploadedFileName?: string | null;
  disabled?: boolean;
}

export const DocumentDropzone: React.FC<DocumentDropzoneProps> = ({
  label = 'Official Document Proof (PDF / PNG / JPG)',
  description = 'Upload official certificate, offer letter, or proceedings (Max 10MB).',
  onUploadSuccess,
  onRemove,
  uploadedFileName,
  disabled = false,
}) => {
  const { error: toastError, success: toastSuccess } = useToast();
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFile = async (file: File) => {
    setErrorMessage(null);

    // Validate size (10MB)
    if (file.size > 10 * 1024 * 1024) {
      const err = 'File size exceeds maximum limit of 10MB.';
      setErrorMessage(err);
      toastError(err);
      return;
    }

    // Validate mime type
    const allowed = ['application/pdf', 'image/png', 'image/jpeg', 'image/jpg'];
    if (!allowed.includes(file.type)) {
      const err = 'Only PDF, PNG, and JPEG formats are supported.';
      setErrorMessage(err);
      toastError(err);
      return;
    }

    setIsUploading(true);
    try {
      const formData = new FormData();
      formData.append('file', file);

      const res = await apiClient.post<UploadSuccessData>(
        '/uploads/document',
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        }
      );

      toastSuccess(`Document "${file.name}" uploaded securely!`);
      onUploadSuccess({
        ...res.data,
        file_name: file.name,
      });
    } catch (err: unknown) {
      const axiosErr = err as {
        response?: { data?: { detail?: string } };
      };
      const msg =
        axiosErr.response?.data?.detail || 'Failed to upload document proof.';
      setErrorMessage(msg);
      toastError(msg);
    } finally {
      setIsUploading(false);
    }
  };

  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    if (!disabled && !isUploading) {
      setIsDragging(true);
    }
  };

  const onDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (disabled || isUploading) return;

    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFile(e.dataTransfer.files[0]);
    }
  };

  const onInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFile(e.target.files[0]);
    }
  };

  return (
    <div className="space-y-1.5">
      <label className="block text-xs font-semibold text-ink-secondary uppercase tracking-eyebrow">
        {label}
      </label>

      {uploadedFileName ? (
        <div className="flex items-center justify-between p-3 rounded-lg border border-emerald-500/30 bg-emerald-500/5 text-ink transition-all">
          <div className="flex items-center space-x-2.5 overflow-hidden">
            <div className="p-1.5 rounded-full bg-emerald-500/20 text-emerald-600 shrink-0">
              <FileCheck className="h-4 w-4" />
            </div>
            <div className="truncate">
              <p className="text-xs font-semibold text-ink truncate">
                {uploadedFileName}
              </p>
              <p className="text-[10px] text-emerald-600 font-medium">
                SHA-256 verified proof attached
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onRemove}
            className="text-ink-muted hover:text-red-500 p-1 rounded-md transition-colors"
            title="Remove document"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : (
        <div
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
          onDrop={onDrop}
          onClick={() => !isUploading && !disabled && fileInputRef.current?.click()}
          className={`flex flex-col items-center justify-center p-4 rounded-lg border-2 border-dashed transition-all cursor-pointer text-center ${
            isDragging
              ? 'border-primary bg-primary/5 scale-[1.01]'
              : 'border-hairline bg-surface hover:bg-canvas-soft hover:border-hairline-strong'
          } ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.png,.jpg,.jpeg"
            className="hidden"
            onChange={onInputChange}
            disabled={disabled || isUploading}
          />

          {isUploading ? (
            <div className="flex flex-col items-center space-y-1.5 py-2">
              <Loader2 className="h-6 w-6 text-primary animate-spin" />
              <p className="text-xs font-medium text-ink">
                Uploading and computing SHA-256 signature...
              </p>
            </div>
          ) : (
            <div className="flex flex-col items-center space-y-1 py-1">
              <div className="p-2 rounded-full bg-canvas-soft text-ink-secondary mb-1">
                <UploadCloud className="h-5 w-5" />
              </div>
              <p className="text-xs font-semibold text-ink">
                Drop your certificate file here, or{' '}
                <span className="text-primary hover:underline">browse</span>
              </p>
              <p className="text-[11px] text-ink-muted">{description}</p>
            </div>
          )}
        </div>
      )}

      {errorMessage && (
        <div className="flex items-center space-x-1.5 text-xs text-red-600 mt-1">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
    </div>
  );
};
