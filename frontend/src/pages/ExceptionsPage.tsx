import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { extractErrorMessage } from '../api/client';
import { Money } from '../components/Money';
import { StatusBadge } from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import type { ExceptionItem } from '../types/api';

export const ExceptionsPage: React.FC = () => {
  const { pushToast } = useToast();
  const [items, setItems] = useState<ExceptionItem[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [severity, setSeverity] = useState('');
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const [listR, sumR] = await Promise.all([
        api.get('/exceptions', { params: { severity: severity || undefined } }),
        api.get('/exceptions/summary'),
      ]);
      setItems(listR.data.data);
      setSummary(sumR.data.data);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [severity]);

  const handleReview = async (discId: number) => {
    try {
      await api.post(`/exceptions/discrepancies/${discId}/review`, {});
      pushToast('Discrepancy marked as reviewed', 'success');
      load();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Exception Management</h1>
          <p className="text-sm text-slate-500">Investigate flagged invoices and resolve reconciliation discrepancies</p>
        </div>
        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="WARNING">WARNING</option>
        </select>
      </div>

      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <div className="bg-white rounded-xl border p-4">
            <div className="text-xs text-slate-500 uppercase">Flagged Invoices</div>
            <div className="text-2xl font-bold mt-1">{summary.total_flagged}</div>
          </div>
          <div className="bg-white rounded-xl border p-4">
            <div className="text-xs text-slate-500 uppercase">Open Critical</div>
            <div className="text-2xl font-bold mt-1 text-rose-600">{summary.total_open_critical}</div>
          </div>
          <div className="bg-white rounded-xl border p-4">
            <div className="text-xs text-slate-500 uppercase">Open Warnings</div>
            <div className="text-2xl font-bold mt-1 text-amber-600">{summary.total_open_warning}</div>
          </div>
          <div className="bg-white rounded-xl border p-4">
            <div className="text-xs text-slate-500 uppercase">Total Impact</div>
            <div className="text-2xl font-bold mt-1 text-rose-700"><Money value={summary.total_impact} /></div>
          </div>
        </div>
      )}

      {loading ? (
        <div className="py-10 text-center text-slate-500">Loading exceptions...</div>
      ) : items.length === 0 ? (
        <div className="bg-white rounded-xl border p-10 text-center text-slate-400">
          No flagged invoices match the selected filter.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <div key={item.invoice_id} className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2.5">
                    <Link to={`/invoices/${item.invoice_id}`} className="text-lg font-bold text-brand-600 hover:underline">
                      {item.invoice_number}
                    </Link>
                    <StatusBadge status={item.status} />
                  </div>
                  <div className="text-xs text-slate-500">
                    {item.vendor_name} · PO {item.po_number} · {item.invoice_date} · <Money value={item.total_amount} />
                  </div>
                </div>
                <Link
                  to={`/invoices/${item.invoice_id}`}
                  className="text-xs font-medium rounded-lg border border-slate-300 px-3 py-1.5 hover:bg-slate-50"
                >
                  Open Invoice Detail →
                </Link>
              </div>

              <div className="space-y-2">
                {item.discrepancies.map((d) => (
                  <div key={d.id} className="flex items-center justify-between gap-3 rounded-lg bg-slate-50 border border-slate-200 px-3.5 py-2.5 text-sm">
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={d.severity} />
                        <span className="font-semibold">{d.kind}</span>
                        <StatusBadge status={d.resolution_status} />
                      </div>
                      <p className="text-slate-700">{d.message}</p>
                    </div>
                    {d.resolution_status === 'OPEN' && (
                      <button
                        type="button"
                        onClick={() => handleReview(d.id)}
                        className="shrink-0 rounded-lg border border-slate-300 bg-white hover:bg-slate-100 px-3 py-1 text-xs font-medium"
                      >
                        Mark Reviewed
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
