"use client";

import { useState, useRef, useCallback } from "react";
import {
  Upload,
  Plus,
  CheckCircle2,
  AlertCircle,
  Loader2,
  FileText,
  Package,
  X,
  ChevronDown,
} from "lucide-react";
import useSWR, { mutate } from "swr";
import { fetchProducts, createProduct, uploadCsvReviews } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { Product, ProductCreate } from "@/lib/api";

// ─── Create Product Modal ─────────────────────────────────────────

const CATEGORIES = [
  "Air Conditioners",
  "Fans",
  "Water Heaters",
  "Mixers & Grinders",
  "Lights & Luminaires",
  "Cables & Wires",
  "Switches & Sockets",
  "Geysers",
  "Iron & Garment Care",
  "Other",
];

function CreateProductModal({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (p: Product) => void;
}) {
  const [form, setForm] = useState<ProductCreate>({
    name: "",
    category: "",
    sub_category: "",
    sku: "",
    description: "",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const payload: ProductCreate = {
        name: form.name.trim(),
        category: form.category,
        ...(form.sub_category?.trim() && { sub_category: form.sub_category.trim() }),
        ...(form.sku?.trim() && { sku: form.sku.trim() }),
        ...(form.description?.trim() && { description: form.description.trim() }),
      };
      const product = await createProduct(payload);
      await mutate("all-products");
      onCreated(product);
    } catch (err: any) {
      setError(err.message ?? "Failed to create product");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-product-title"
    >
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md">
        <div className="flex items-center justify-between px-6 py-4 border-b">
          <h2 id="create-product-title" className="font-semibold text-lg">
            Create New Product
          </h2>
          <button
            onClick={onClose}
            className="text-muted-foreground hover:text-foreground"
            aria-label="Close dialog"
          >
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="px-6 py-4 space-y-4">
          {/* Name */}
          <div>
            <label
              htmlFor="p-name"
              className="block text-sm font-medium mb-1"
            >
              Product Name <span className="text-red-500">*</span>
            </label>
            <input
              id="p-name"
              required
              minLength={2}
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g. Havells Inverter AC 1.5 Ton"
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-havells-red/40"
            />
          </div>

          {/* Category */}
          <div>
            <label
              htmlFor="p-category"
              className="block text-sm font-medium mb-1"
            >
              Category <span className="text-red-500">*</span>
            </label>
            <div className="relative">
              <select
                id="p-category"
                required
                value={form.category}
                onChange={(e) =>
                  setForm({ ...form, category: e.target.value })
                }
                className="w-full border rounded-lg px-3 py-2 text-sm appearance-none focus:outline-none focus:ring-2 focus:ring-havells-red/40"
              >
                <option value="">Select category…</option>
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <ChevronDown
                size={14}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground pointer-events-none"
                aria-hidden="true"
              />
            </div>
          </div>

          {/* Sub-category */}
          <div>
            <label
              htmlFor="p-subcat"
              className="block text-sm font-medium mb-1"
            >
              Sub-category{" "}
              <span className="text-muted-foreground font-normal text-xs">
                (optional)
              </span>
            </label>
            <input
              id="p-subcat"
              value={form.sub_category}
              onChange={(e) =>
                setForm({ ...form, sub_category: e.target.value })
              }
              placeholder="e.g. Inverter AC, BLDC Fan"
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-havells-red/40"
            />
          </div>

          {/* SKU */}
          <div>
            <label
              htmlFor="p-sku"
              className="block text-sm font-medium mb-1"
            >
              SKU{" "}
              <span className="text-muted-foreground font-normal text-xs">
                (optional)
              </span>
            </label>
            <input
              id="p-sku"
              value={form.sku}
              onChange={(e) => setForm({ ...form, sku: e.target.value })}
              placeholder="e.g. HAC-INV-1.5T"
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-havells-red/40"
            />
          </div>

          {/* Description */}
          <div>
            <label
              htmlFor="p-desc"
              className="block text-sm font-medium mb-1"
            >
              Description{" "}
              <span className="text-muted-foreground font-normal text-xs">
                (optional)
              </span>
            </label>
            <textarea
              id="p-desc"
              rows={2}
              value={form.description}
              onChange={(e) =>
                setForm({ ...form, description: e.target.value })
              }
              placeholder="Brief product description"
              className="w-full border rounded-lg px-3 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-havells-red/40"
            />
          </div>

          {error && (
            <p className="text-sm text-red-600 flex items-center gap-1.5">
              <AlertCircle size={13} />
              {error}
            </p>
          )}

          <div className="flex gap-3 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 border rounded-lg py-2 text-sm hover:bg-muted transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="flex-1 bg-havells-red text-white rounded-lg py-2 text-sm font-medium disabled:opacity-40 hover:bg-red-700 transition-colors flex items-center justify-center gap-1.5"
            >
              {loading ? (
                <Loader2 size={14} className="animate-spin" />
              ) : (
                <Plus size={14} />
              )}
              {loading ? "Creating…" : "Create Product"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ─── CSV Drop Zone ────────────────────────────────────────────────

function CsvDropZone({
  file,
  onFile,
  disabled,
}: {
  file: File | null;
  onFile: (f: File) => void;
  disabled?: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      const f = e.dataTransfer.files[0];
      if (f?.name.endsWith(".csv")) onFile(f);
    },
    [onFile]
  );

  return (
    <div
      onClick={() => !disabled && inputRef.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        "border-2 border-dashed rounded-xl p-8 flex flex-col items-center justify-center gap-3 cursor-pointer transition-colors select-none",
        dragging
          ? "border-havells-red bg-red-50"
          : "border-border hover:border-havells-red/50 hover:bg-muted/30",
        disabled && "opacity-50 cursor-not-allowed"
      )}
      role="button"
      tabIndex={0}
      aria-label="Drop CSV file here or click to browse"
      onKeyDown={(e) =>
        e.key === "Enter" && !disabled && inputRef.current?.click()
      }
    >
      <input
        ref={inputRef}
        type="file"
        accept=".csv"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onFile(f);
          e.target.value = "";
        }}
        disabled={disabled}
        aria-hidden="true"
      />

      {file ? (
        <>
          <FileText size={28} className="text-havells-red" aria-hidden="true" />
          <div className="text-center">
            <p className="font-medium text-sm">{file.name}</p>
            <p className="text-xs text-muted-foreground mt-0.5">
              {(file.size / 1024).toFixed(1)} KB — Click to replace
            </p>
          </div>
        </>
      ) : (
        <>
          <Upload size={28} className="text-muted-foreground" aria-hidden="true" />
          <div className="text-center">
            <p className="font-medium text-sm">Drop CSV here or click to browse</p>
            <p className="text-xs text-muted-foreground mt-1">
              Required column: <code className="bg-muted px-1 rounded">text</code>
              &nbsp;· Optional:{" "}
              <code className="bg-muted px-1 rounded">rating</code>,{" "}
              <code className="bg-muted px-1 rounded">date</code>,{" "}
              <code className="bg-muted px-1 rounded">source</code>,{" "}
              <code className="bg-muted px-1 rounded">location</code>
            </p>
          </div>
        </>
      )}
    </div>
  );
}

// ─── Upload Result Banner ─────────────────────────────────────────

function UploadResult({
  result,
  onDismiss,
}: {
  result: { success: boolean; message: string; trace_id: string };
  onDismiss: () => void;
}) {
  return (
    <div
      className={cn(
        "rounded-xl border p-4 flex items-start gap-3",
        result.success
          ? "bg-emerald-50 border-emerald-200"
          : "bg-red-50 border-red-200"
      )}
      role="status"
      aria-live="polite"
    >
      {result.success ? (
        <CheckCircle2
          size={18}
          className="text-emerald-600 shrink-0 mt-0.5"
          aria-hidden="true"
        />
      ) : (
        <AlertCircle
          size={18}
          className="text-red-500 shrink-0 mt-0.5"
          aria-hidden="true"
        />
      )}
      <div className="flex-1">
        <p
          className={cn(
            "font-semibold text-sm",
            result.success ? "text-emerald-800" : "text-red-700"
          )}
        >
          {result.success ? "Upload successful!" : "Upload failed"}
        </p>
        <p className="text-xs mt-0.5 text-muted-foreground">{result.message}</p>
        {result.success && (
          <p className="text-xs text-muted-foreground mt-1">
            Pipeline running in background. Check Dashboard in ~60s for results.
            <br />
            Trace ID:{" "}
            <code className="font-mono bg-white/60 px-1 rounded">
              {result.trace_id}
            </code>
          </p>
        )}
      </div>
      <button
        onClick={onDismiss}
        className="text-muted-foreground hover:text-foreground shrink-0"
        aria-label="Dismiss"
      >
        <X size={14} />
      </button>
    </div>
  );
}

// ─── Main Upload Page ─────────────────────────────────────────────

export function UploadPage() {
  const { data: products, isLoading: productsLoading } = useSWR(
    "all-products",
    () => fetchProducts()
  );

  const [selectedProductId, setSelectedProductId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<{
    success: boolean;
    message: string;
    trace_id: string;
  } | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);

  const selectedProduct = (products ?? []).find(
    (p) => p.id === selectedProductId
  );

  const handleUpload = async () => {
    if (!selectedProductId || !file) return;
    setUploading(true);
    setUploadResult(null);
    try {
      const result = await uploadCsvReviews(selectedProductId, file);
      setUploadResult({
        success: true,
        message: result.message,
        trace_id: result.trace_id,
      });
      setFile(null);
    } catch (err: any) {
      setUploadResult({
        success: false,
        message: err.message ?? "Upload failed",
        trace_id: "",
      });
    } finally {
      setUploading(false);
    }
  };

  const canUpload = !!selectedProductId && !!file && !uploading;

  return (
    <>
      {showCreateModal && (
        <CreateProductModal
          onClose={() => setShowCreateModal(false)}
          onCreated={(p) => {
            setShowCreateModal(false);
            setSelectedProductId(p.id);
          }}
        />
      )}

      <div className="p-6 space-y-6 max-w-3xl">
        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Upload Reviews</h1>
          <p className="text-muted-foreground text-sm mt-1">
            Ingest customer reviews via CSV to trigger the full AI processing
            pipeline
          </p>
        </div>

        {/* Upload result */}
        {uploadResult && (
          <UploadResult
            result={uploadResult}
            onDismiss={() => setUploadResult(null)}
          />
        )}

        {/* Step 1 — Select product */}
        <div className="rounded-xl border bg-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="w-6 h-6 rounded-full bg-havells-red text-white text-xs font-bold flex items-center justify-center shrink-0">
                1
              </span>
              <h2 className="font-semibold">Select Product</h2>
            </div>
            <button
              onClick={() => setShowCreateModal(true)}
              className="flex items-center gap-1.5 text-xs text-havells-red hover:text-red-700 font-medium border border-havells-red/30 rounded-lg px-3 py-1.5 hover:bg-red-50 transition-colors"
            >
              <Plus size={13} />
              New Product
            </button>
          </div>

          {productsLoading ? (
            <div className="flex items-center gap-2 text-muted-foreground text-sm py-2">
              <Loader2 size={14} className="animate-spin" />
              Loading products…
            </div>
          ) : (products ?? []).length === 0 ? (
            <div className="text-center py-6 space-y-2">
              <Package
                size={28}
                className="text-muted-foreground mx-auto"
                aria-hidden="true"
              />
              <p className="text-sm text-muted-foreground">
                No products yet. Create one to get started.
              </p>
              <button
                onClick={() => setShowCreateModal(true)}
                className="text-sm text-havells-red font-medium hover:underline"
              >
                Create your first product →
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {(products ?? []).map((p) => (
                <button
                  key={p.id}
                  onClick={() => setSelectedProductId(p.id)}
                  className={cn(
                    "text-left rounded-lg border p-3 transition-colors",
                    selectedProductId === p.id
                      ? "border-havells-red bg-red-50"
                      : "hover:border-havells-red/30 hover:bg-muted/30"
                  )}
                  aria-pressed={selectedProductId === p.id}
                >
                  <p className="font-medium text-sm truncate">{p.name}</p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {p.category}
                    {p.sku && ` · ${p.sku}`}
                    {" · "}
                    {p.review_count} reviews
                  </p>
                </button>
              ))}
            </div>
          )}

          {selectedProduct && (
            <div className="flex items-center gap-2 text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">
              <CheckCircle2 size={12} aria-hidden="true" />
              Selected:{" "}
              <span className="font-medium">{selectedProduct.name}</span>
              <span className="text-muted-foreground font-mono ml-auto">
                {selectedProduct.id.slice(0, 8)}…
              </span>
            </div>
          )}
        </div>

        {/* Step 2 — Upload CSV */}
        <div className="rounded-xl border bg-card p-5 space-y-3">
          <div className="flex items-center gap-2">
            <span className="w-6 h-6 rounded-full bg-havells-red text-white text-xs font-bold flex items-center justify-center shrink-0">
              2
            </span>
            <h2 className="font-semibold">Upload CSV File</h2>
          </div>

          <CsvDropZone
            file={file}
            onFile={setFile}
            disabled={!selectedProductId}
          />

          {!selectedProductId && (
            <p className="text-xs text-muted-foreground text-center">
              Select a product above to enable file upload
            </p>
          )}
        </div>

        {/* Step 3 — Submit */}
        <div className="rounded-xl border bg-card p-5 space-y-3">
          <div className="flex items-center gap-2">
            <span className="w-6 h-6 rounded-full bg-havells-red text-white text-xs font-bold flex items-center justify-center shrink-0">
              3
            </span>
            <h2 className="font-semibold">Start Processing</h2>
          </div>

          <p className="text-sm text-muted-foreground">
            The pipeline will run in the background: ingestion → metadata
            enrichment → theme discovery → aspect sentiment → embedding →
            trend analysis → recommendations.
          </p>

          <button
            onClick={handleUpload}
            disabled={!canUpload}
            className="w-full flex items-center justify-center gap-2 py-3 bg-havells-red text-white font-medium rounded-lg disabled:opacity-40 hover:bg-red-700 transition-colors"
            aria-busy={uploading}
          >
            {uploading ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                Uploading & starting pipeline…
              </>
            ) : (
              <>
                <Upload size={16} />
                Upload &amp; Process Reviews
              </>
            )}
          </button>
        </div>

        {/* CSV format guide */}
        <details className="rounded-xl border bg-card overflow-hidden">
          <summary className="px-5 py-3 text-sm font-medium cursor-pointer hover:bg-muted/30 flex items-center gap-2">
            <FileText size={14} className="text-muted-foreground" />
            CSV Format Reference
          </summary>
          <div className="px-5 pb-4 space-y-3 text-sm">
            <table className="w-full text-xs border-collapse mt-2">
              <thead>
                <tr className="bg-muted/50">
                  <th className="text-left border px-3 py-1.5 font-semibold">
                    Column
                  </th>
                  <th className="text-left border px-3 py-1.5 font-semibold">
                    Required
                  </th>
                  <th className="text-left border px-3 py-1.5 font-semibold">
                    Format
                  </th>
                  <th className="text-left border px-3 py-1.5 font-semibold">
                    Example
                  </th>
                </tr>
              </thead>
              <tbody>
                {[
                  ["text", "✅ Yes", "Plain text", "Great product, fast cooling"],
                  ["rating", "No", "1.0 – 5.0", "4.5"],
                  ["date", "No", "YYYY-MM-DD", "2026-06-15"],
                  ["source", "No", "String", "amazon"],
                  ["location", "No", "City name", "Delhi"],
                  ["reviewer_id", "No", "String", "user_123"],
                ].map(([col, req, fmt, ex]) => (
                  <tr key={col} className="border-b last:border-0">
                    <td className="border px-3 py-1.5 font-mono">{col}</td>
                    <td className="border px-3 py-1.5">{req}</td>
                    <td className="border px-3 py-1.5 text-muted-foreground">
                      {fmt}
                    </td>
                    <td className="border px-3 py-1.5 text-muted-foreground italic">
                      {ex}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-xs text-muted-foreground">
              Max 10,000 rows per upload. Encoding must be UTF-8.
            </p>
          </div>
        </details>
      </div>
    </>
  );
}
