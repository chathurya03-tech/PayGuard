import React, { useEffect, useState } from 'react';
import api, { extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const { pushToast } = useToast();
  const [pricePct, setPricePct] = useState('1.000');
  const [priceAbs, setPriceAbs] = useState('0');
  const [qtyUnits, setQtyUnits] = useState('0');
  const [amountTol, setAmountTol] = useState('0.01');
  const [dupDays, setDupDays] = useState('7');

  useEffect(() => {
    api.get('/settings/reconciliation').then((r) => {
      const d = r.data.data;
      setPricePct(d.price_tolerance_pct);
      setPriceAbs(d.price_tolerance_abs);
      setQtyUnits(d.qty_tolerance_units);
      setAmountTol(d.amount_tolerance);
      setDupDays(String(d.duplicate_window_days));
    });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.patch('/settings/reconciliation', {
        price_tolerance_pct: pricePct,
        price_tolerance_abs: priceAbs,
        qty_tolerance_units: qtyUnits,
        amount_tolerance: amountTol,
        duplicate_window_days: Number(dupDays),
      });
      pushToast('Reconciliation tolerance settings updated', 'success');
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  return (
    <div className="max-w-xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Reconciliation Settings</h1>
        <p className="text-sm text-slate-500">Configurable tolerance thresholds used by the deterministic matching engine</p>
      </div>

      <form onSubmit={handleSave} className="bg-white rounded-xl border border-slate-200 p-6 space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Price Tolerance (%)</label>
          <input value={pricePct} onChange={(e) => setPricePct(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Price Tolerance (Absolute ₹)</label>
          <input value={priceAbs} onChange={(e) => setPriceAbs(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Quantity Tolerance (Units)</label>
          <input value={qtyUnits} onChange={(e) => setQtyUnits(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Amount Rounding Tolerance (₹)</label>
          <input value={amountTol} onChange={(e) => setAmountTol(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Duplicate Content Window (Days)</label>
          <input type="number" value={dupDays} onChange={(e) => setDupDays(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        </div>

        {user?.role === 'approver' ? (
          <button type="submit" className="rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 text-sm font-medium">
            Save Thresholds
          </button>
        ) : (
          <p className="text-xs text-slate-500">Only users with the <strong>approver</strong> role can modify tolerance thresholds.</p>
        )}
      </form>
    </div>
  );
};
