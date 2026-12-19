import { useState } from "react";
import { AlertCircle, CheckCircle2, Upload, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { CsvCommitResponse, CsvPreviewResponse } from "@/types/fleet";

interface CsvImportModalProps {
  title: string;
  description: string;
  open: boolean;
  onClose: () => void;
  onPreview: (file: File) => Promise<CsvPreviewResponse>;
  onCommit: (file: File) => Promise<CsvCommitResponse>;
  onSuccess: () => void;
}

export function CsvImportModal({
  title,
  description,
  open,
  onClose,
  onPreview,
  onCommit,
  onSuccess,
}: CsvImportModalProps) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<CsvPreviewResponse | null>(null);
  const [result, setResult] = useState<CsvCommitResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!open) return null;

  const handleClose = () => {
    setFile(null);
    setPreview(null);
    setResult(null);
    setError(null);
    onClose();
  };

  const handlePreview = async () => {
    if (!file) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const data = await onPreview(file);
      setPreview(data);
    } catch (err) {
      setError((err as Error).message);
      setPreview(null);
    } finally {
      setBusy(false);
    }
  };

  const handleCommit = async () => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const data = await onCommit(file);
      setResult(data);
      onSuccess();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <Card className="max-h-[90vh] w-full max-w-2xl overflow-y-auto">
        <CardHeader className="flex flex-row items-start justify-between gap-4">
          <div>
            <CardTitle>{title}</CardTitle>
            <CardDescription>{description}</CardDescription>
          </div>
          <Button variant="ghost" size="icon" onClick={handleClose} aria-label="Close modal">
            <X className="h-4 w-4" />
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="csv-upload-input">CSV File</Label>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input
                id="csv-upload-input"
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => {
                  setFile(e.target.files?.[0] ?? null);
                  setPreview(null);
                  setResult(null);
                  setError(null);
                }}
              />
              <Button variant="secondary" onClick={handlePreview} disabled={!file || busy}>
                <Upload className="h-4 w-4" />
                Validate & Preview
              </Button>
            </div>
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {preview && (
            <div className="space-y-3 rounded-lg border border-border bg-background/50 p-4">
              <div className="flex flex-wrap gap-2">
                <Badge variant="secondary">{preview.total_rows} total rows</Badge>
                <Badge variant="success">{preview.valid_rows} valid</Badge>
                <Badge variant="warning">{preview.duplicate_rows} duplicates skipped</Badge>
                <Badge variant={preview.invalid_rows > 0 ? "destructive" : "outline"}>
                  {preview.invalid_rows} invalid
                </Badge>
              </div>

              {preview.duplicate_keys.length > 0 && (
                <p className="text-xs text-amber-300">
                  Duplicates detected: {preview.duplicate_keys.join(", ")}
                </p>
              )}

              {preview.errors.length > 0 && (
                <div className="max-h-40 overflow-y-auto rounded border border-red-500/30 bg-red-500/5 p-2.5 text-xs text-red-200">
                  <p className="mb-1 font-semibold">Row-level errors:</p>
                  <ul className="space-y-1">
                    {preview.errors.map((err, idx) => (
                      <li key={idx}>
                        Row {err.row_number}
                        {err.field ? ` (${err.field})` : ""}: {err.message}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <Button variant="outline" size="sm" onClick={handleClose}>
                  Cancel
                </Button>
                <Button
                  size="sm"
                  onClick={handleCommit}
                  disabled={preview.valid_rows === 0 || busy}
                >
                  Import {preview.valid_rows} Valid Row{preview.valid_rows === 1 ? "" : "s"}
                </Button>
              </div>
            </div>
          )}

          {result && (
            <div className="flex items-start gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-200">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-medium">
                  Imported {result.imported_count} of {result.total_rows} rows.
                </p>
                <p className="text-xs text-emerald-200/80">
                  Skipped {result.skipped_duplicates} duplicate(s) and {result.skipped_invalid}{" "}
                  invalid row(s).
                </p>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
