import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Plus } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { Money } from '../components/Money';
import { StatusBadge } from '../components/StatusBadge';
import { useToast } from '../context/ToastContext';
import type { Invoice, Vendor, VendorStats } from '../types/api';

export const VendorsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { pushToast } = useToast();
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [detail, setDetail] = useState<Vendor | null>(null);
  const [stats, setStats] = useState<VendorStats | null>(null);
  const [vendorInvoices, setVendorInvoices] = useState<Invoice[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [taxId, setTaxId] = useState('');

  const loadList = async () => {
    try {
      const r = await api.get('/vendors?page_size=50');
      setVendors(r.data.data);
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  useEffect(() => {
    if (id) {
      Promise.all([
        api.get(`/vendors/${id}`),
        api.get(`/vendors/${id}/stats`),
        api.get(`/vendors/${id}/invoices`),
      ])
        .then(([vR, sR, iR]) => {
          setDetail(vR.data.data);
          setStats(sR.data.data);
          setVendorInvoices(iR.data.data);
        })
        .catch((e) => pushToast(extractErrorMessage(e), 'error'));
    } else {
      setDetail(null);
      loadList();
    }
  }, [id]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/vendors', { name, email: email || null, tax_id: taxId || null });
      pushToast('Vendor created', 'success');
      setShowCreate(false);
      setName('');
      setEmail('');
      setTaxId('');
      loadList();
    } catch (err) {
      pushToast(extractErrorMessage(err), 'error');
    }
  };

  if (detail && stats) {
    return (
      <div className="space-y-6">
        <div>
          <Link to="/vendors" className="text-xs text-brand-600 hover:underline">← Back to Vendors</Link>
          <div className="flex items-center gap-3 mt-1">
            <h1 className="text-2xl font-bold text-slate-900">{detail.name}</h1>
            <StatusBadge status={detail.status} />
          </div>
          <p className="text-sm text-slate-500">{detail.email || 'No email'} · GSTIN: {detail.tax_id || '—'}</p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <div className="bg-white rounded-xl border p-4">
            <div className="text-xs text-slate-500 uppercase">Total Billed</div>
            <div className="text-xl font-bold mt-1"><Money value={stats.total_billed} /></div>
          </div>
          <div className="bg-white rounded-xl border p-4">
            <div className="text-xs text-slate-500 uppercase">Invoices</div>
            <div className="text-xl font-bold mt-1">{stats.invoice_count}</div>
          </div>
          <div className="bg-white rounded-xl border p-4">
            <div className="text-xs text-slate-500 uppercase">Flagged Rate</div>
            <div className="text-xl font-bold mt-1 text-amber-600">{(stats.flagged_rate * 100).toFixed(1)}%</div>
          </div>
          <div className="bg-white rounded-xl border p-4">
            <div className="text-xs text-slate-500 uppercase">Open Discrepancies</div>
            <div className="text-xl font-bold mt-1 text-rose-600"><Money value={stats.open_discrepancy_value} /></div>
          </div>
        </div>

        <div className="bg-white rounded-xl border overflow-hidden">
          <div className="px-5 py-3 border-b font-semibold text-sm">Vendor Invoice History</div>
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b text-slate-600">
              <tr>
                <th className="px-4 py-3">Invoice #</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3 text-right">Total</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {vendorInvoices.map((inv) => (
                <tr key={inv.id}>
                  <td className="px-4 py-3 font-medium">
                    <Link to={`/invoices/${inv.id}`} className="text-brand-600 hover:underline">{inv.invoice_number}</Link>
                  </td>
                  <td className="px-4 py-3">{inv.invoice_date}</td>
                  <td className="px-4 py-3 text-right"><Money value={inv.total_amount} /></td>
                  <td className="px-4 py-3"><StatusBadge status={inv.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Vendors</h1>
          <p className="text-sm text-slate-500">Supplier directory, tax IDs, and spend history</p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white px-4 py-2 text-sm font-medium"
        >
          <Plus className="h-4 w-4" /> Add Vendor
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-slate-600">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Email</th>
              <th className="px-4 py-3">GSTIN / Tax ID</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {vendors.map((v) => (
              <tr key={v.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium">
                  <Link to={`/vendors/${v.id}`} className="text-brand-600 hover:underline">{v.name}</Link>
                </td>
                <td className="px-4 py-3 text-slate-600">{v.email || '—'}</td>
                <td className="px-4 py-3 font-mono text-xs">{v.tax_id || '—'}</td>
                <td className="px-4 py-3"><StatusBadge status={v.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showCreate && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={handleCreate} className="bg-white rounded-xl max-w-md w-full p-6 space-y-3">
            <h2 className="text-lg font-bold">Add Vendor</h2>
            <input required placeholder="Vendor Name" value={name} onChange={(e) => setName(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <input type="email" placeholder="Billing Email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <input placeholder="15-char GSTIN (optional)" value={taxId} onChange={(e) => setTaxId(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-lg bg-brand-600 text-white text-sm font-medium">Create</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
