import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { extractErrorMessage } from '../api/client';
import { Money } from '../components/Money';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export const ReportsPage: React.FC = () => {
  const { user } = useAuth();
  const { pushToast } = useToast();
  const [rates, setRates] = useState<any[]>([]);
  const [aging, setAging] = useState<any[]>([]);
  const [duplicates, setDuplicates] = useState<any[]>([]);
  const [pricePct, setPricePct] = useState('1.000');
  const [priceAbs, setPriceAbs] = useState('0');
  const [qtyUnits, setQtyUnits] = useState('0');
  const [amountTol, setAmountTol] = useState('0.01');
  const [dupDays, setDupDays] = useState('7');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get('/reports/vendor-discrepancy-rates'),
      api.get('/reports/pending-approvals-aging'),
      api.get('/reports/duplicates'),
      api.get('/settings/reconciliation'),
    ])
      .then(([r1, r2, r3, sR]) => {
        setRates(r1.data.data);
        setAging(r2.data.data);
        setDuplicates(r3.data.data);
        const s = sR.data.data;
        setPricePct(s.price_tolerance_pct);
        setPriceAbs(s.price_tolerance_abs);
        setQtyUnits(s.qty_tolerance_units);
        setAmountTol(s.amount_tolerance);
        setDupDays(String(s.duplicate_window_days));
      })
      .catch((e) => pushToast(extractErrorMessage(e), 'error'))
      .finally(() => setLoading(false));
  }, []);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.put('/settings/reconciliation', {
        price_tolerance_pct: pricePct,
        price_tolerance_abs: priceAbs,
        qty_tolerance_units: qtyUnits,
        amount_tolerance: amountTol,
        duplicate_window_days: Number(dupDays),
      });
      pushToast('Reconciliation settings updated', 'success');
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  const handleApplySettings = async () => {
    try {
      const r = await api.post('/settings/reconciliation/apply');
      pushToast(`Re-reconciled ${r.data.data.reconciled_invoices} open invoices`, 'success');
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) return <div className="py-12 text-center text-slate-500">Loading SQL analytics reports...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">SQL Analytics &amp; Reports</h1>
        <p className="text-sm text-slate-500">Window-function, ROLLUP, and view-backed PostgreSQL reports</p>
      </div>

      {/* Duplicate Invoices */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-3.5 border-b font-semibold text-sm">Duplicate &amp; Suspected Duplicate Invoices</div>
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-slate-600">
            <tr>
              <th className="px-4 py-3">Invoice</th>
              <th className="px-4 py-3">Duplicate Of</th>
              <th className="px-4 py-3">Vendor</th>
              <th className="px-4 py-3">Rule</th>
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3 text-right">Amount</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {duplicates.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-400">No duplicate invoices detected.</td></tr>
            ) : (
              duplicates.map((d) => (
                <tr key={d.invoice_id}>
                  <td className="px-4 py-3 font-medium">
                    <Link to={`/invoices/${d.invoice_id}`} className="text-brand-600 hover:underline">{d.invoice_number}</Link>
                  </td>
                  <td className="px-4 py-3">
                    <Link to={`/invoices/${d.duplicate_of_id}`} className="text-slate-700 hover:underline">{d.duplicate_of_number}</Link>
                  </td>
                  <td className="px-4 py-3">{d.vendor_name}</td>
                  <td className="px-4 py-3"><StatusBadge status={d.rule === 'NUMBER' ? 'CRITICAL' : 'WARNING'} /></td>
                  <td className="px-4 py-3">{d.invoice_date}</td>
                  <td className="px-4 py-3 text-right"><Money value={d.total_amount} /></td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pending Approvals Aging */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-3.5 border-b font-semibold text-sm">Pending Approvals Aging (ROLLUP)</div>
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-slate-600">
            <tr>
              <th className="px-4 py-3">Vendor</th>
              <th className="px-4 py-3 text-right">0–7 Days</th>
              <th className="px-4 py-3 text-right">8–30 Days</th>
              <th className="px-4 py-3 text-right">31+ Days</th>
              <th className="px-4 py-3 text-right">Total</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {aging.map((row, idx) => (
              <tr key={idx} className={row.vendor_name === null ? 'bg-slate-50 font-bold' : ''}>
                <td className="px-4 py-3">{row.vendor_name ?? 'All Vendors (Total)'}</td>
                <td className="px-4 py-3 text-right tabular-nums">{row.bucket_0_7}</td>
                <td className="px-4 py-3 text-right tabular-nums">{row.bucket_8_30}</td>
                <td className="px-4 py-3 text-right tabular-nums">{row.bucket_31_plus}</td>
                <td className="px-4 py-3 text-right tabular-nums">{row.total}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* High Discrepancy Rate Vendors */}
      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-3.5 border-b font-semibold text-sm">Vendors Above Average Discrepancy Rate (HAVING COUNT &ge; 3)</div>
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-slate-600">
            <tr>
              <th className="px-4 py-3">Vendor</th>
              <th className="px-4 py-3 text-right">Invoices</th>
              <th className="px-4 py-3 text-right">Flagged</th>
              <th className="px-4 py-3 text-right">Flagged Rate</th>
              <th className="px-4 py-3 text-right">Percentile Rank</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rates.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-400">No vendors exceed the threshold yet.</td></tr>
            ) : (
              rates.map((r) => (
                <tr key={r.vendor_id}>
                  <td className="px-4 py-3 font-medium">
                    <Link to={`/vendors/${r.vendor_id}`} className="text-brand-600 hover:underline">{r.vendor_name}</Link>
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.invoice_count}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.flagged_count}</td>
                  <td className="px-4 py-3 text-right tabular-nums text-rose-600 font-semibold">{(r.flagged_rate * 100).toFixed(1)}%</td>
                  <td className="px-4 py-3 text-right tabular-nums">{(r.percent_rank * 100).toFixed(0)}th</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Reconciliation Settings Panel */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Reconciliation Tolerance Settings</h2>
            <p className="text-xs text-slate-500">Approvers can adjust tolerances and re-run open invoices.</p>
          </div>
          {user?.role === 'approver' && (
            <button
              type="button"
              onClick={handleApplySettings}
              className="rounded-lg border border-slate-300 bg-white hover:bg-slate-50 px-3 py-1.5 text-xs font-medium"
            >
              Re-run reconciliation for open invoices
            </button>
          )}
        </div>
        <form onSubmit={handleSaveSettings} className="grid grid-cols-1 sm:grid-cols-5 gap-3">
          <div>
            <label className="block text-xs text-slate-600 mb-1">Price Tol (%)</label>
            <input value={pricePct} onChange={(e) => setPricePct(e.target.value)} disabled={user?.role !== 'approver'} className="w-full rounded-lg border px-2.5 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Price Tol (₹)</label>
            <input value={priceAbs} onChange={(e) => setPriceAbs(e.target.value)} disabled={user?.role !== 'approver'} className="w-full rounded-lg border px-2.5 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Qty Tol (Units)</label>
            <input value={qtyUnits} onChange={(e) => setQtyUnits(e.target.value)} disabled={user?.role !== 'approver'} className="w-full rounded-lg border px-2.5 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Amount Tol (₹)</label>
            <input value={amountTol} onChange={(e) => setAmountTol(e.target.value)} disabled={user?.role !== 'approver'} className="w-full rounded-lg border px-2.5 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Dup Window (Days)</label>
            <input type="number" value={dupDays} onChange={(e) => setDupDays(e.target.value)} disabled={user?.role !== 'approver'} className="w-full rounded-lg border px-2.5 py-1.5 text-sm" />
          </div>
          {user?.role === 'approver' && (
            <div className="sm:col-span-5">
              <button type="submit" className="rounded-lg bg-brand-600 text-white px-4 py-2 text-sm font-medium">
                Save Settings
              </button>
            </div>
          )}
        </form>
      </div>
    </div>
  );
};
